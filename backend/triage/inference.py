"""Process-local admission and deadlines for the single-GPU Django server."""
import logging
from concurrent.futures import ThreadPoolExecutor, wait
from functools import partial
from threading import BoundedSemaphore, Condition
from time import monotonic

import torch
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import QueryDict
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from services.integrity import IntegrityError

logger = logging.getLogger(__name__)


class Busy(Exception):
    pass


class DeadlineExceeded(Exception):
    pass


class InferenceLane:
    def __init__(self, name, waiting, queue_seconds, total_seconds):
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix=name)
        self.slots = BoundedSemaphore(1 + waiting)
        self.queue_seconds = queue_seconds
        self.total_seconds = total_seconds

    def run(self, prepare):
        if not self.slots.acquire(blocking=False):
            raise Busy
        try:
            # Admission precedes multipart parsing. Only detached inputs reach the worker.
            job = prepare()
            admission = Condition()
            started = expired = False
            now = monotonic()
            latest_start = now + self.queue_seconds

            def execute():
                nonlocal started, expired
                with admission:
                    expired = expired or monotonic() >= latest_start
                    started = not expired
                    admission.notify()
                    if expired:
                        raise Busy
                return job()

            future = self.executor.submit(execute)
        except BaseException:
            self.slots.release()
            raise
        # Never release capacity early on timeout: CUDA work cannot be killed safely.
        # Expired queued jobs retain their slot until dequeued and skip inference.
        future.add_done_callback(lambda _: self.slots.release())
        # Make rejection final even if the timed wait returns before the
        # worker's clock reaches latest_start. Only one side can claim the job.
        with admission:
            admission.wait_for(lambda: started or expired, max(0, latest_start - monotonic()))
            if not started:
                expired = True
                raise Busy
        done, _ = wait([future], timeout=max(0, now + self.total_seconds - monotonic()))
        if not done:
            raise DeadlineExceeded
        return future.result()


vision = InferenceLane("vision", settings.VISION_QUEUE_SIZE, settings.INFERENCE_QUEUE_SECONDS,
                       settings.VISION_TIMEOUT_SECONDS)
text = InferenceLane("symptoms", settings.TEXT_QUEUE_SIZE, settings.INFERENCE_QUEUE_SECONDS,
                     settings.TEXT_TIMEOUT_SECONDS)


def unavailable(message, retry=5):
    return Response({"message": message}, status=503, headers={"Retry-After": str(retry)})


class InferenceView(APIView):
    lane = vision

    def prepare(self, request):
        limit = 13 * 1024 * 1024 if self.lane is vision else 64 * 1024
        try:
            size = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            raise ValidationError({"message": "Invalid request size."}) from None
        if not 0 <= size <= limit:
            raise ValidationError({"message": "Request exceeds the upload limit."})
        data = request.data
        if not isinstance(data, dict):
            raise ValidationError({"message": "Expected a JSON object or form."})
        if request.FILES:
            files = request.FILES.getlist("image")
            if self.lane is text or len(request.FILES) != 1 or len(files) != 1:
                raise ValidationError({"image": ["Upload one image per scan."]})
            upload = files[0]
            if upload.size > 12 * 1024 * 1024:
                raise ValidationError({"image": ["Image exceeds the 12 MB limit."]})
            # Django closes request files on response, including timed-out requests.
            form = QueryDict(mutable=True)
            for key, values in data.lists():
                if key != "image":
                    form.setlist(key, values)
            form["image"] = SimpleUploadedFile(upload.name, upload.read(), upload.content_type)
            data = form
        return partial(self.analyze, data)

    def post(self, request):
        try:
            return self.lane.run(lambda: self.prepare(request))
        except Busy:
            return unavailable("Analysis is busy. Please retry in a few seconds.")
        except DeadlineExceeded:
            return Response({"message": "Analysis timed out. Please try again later."}, status=504)
        except IntegrityError:
            return unavailable("This analysis is temporarily unavailable.", 60)
        except torch.cuda.OutOfMemoryError:
            logger.warning("Inference exceeded GPU memory")
            return unavailable("Analysis is busy. Please try again later.", 15)
