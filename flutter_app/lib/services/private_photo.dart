import 'dart:io';
import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:image_picker/image_picker.dart';
import 'package:path_provider/path_provider.dart';

Future<Uint8List> privatePhoto(XFile picked) async {
  late final Uint8List bytes;
  try {
    bytes = await picked.readAsBytes();
  } finally {
    if (Platform.isAndroid || Platform.isIOS) {
      try {
        final file = File(picked.path);
        final cache = await (await getTemporaryDirectory())
            .resolveSymbolicLinks();
        final path = await file.resolveSymbolicLinks();
        if (path.startsWith('$cache${Platform.pathSeparator}')) {
          await file.delete();
        }
      } on Exception {
        // Only remove a confirmed picker cache copy, never the gallery source.
      }
    }
  }
  // Encode just the pixels so source metadata cannot accompany uploads.
  final codec = await ui.instantiateImageCodec(bytes);
  try {
    final frame = await codec.getNextFrame();
    try {
      final data = await frame.image.toByteData(format: ui.ImageByteFormat.png);
      if (data == null) throw const FormatException();
      return Uint8List.view(
        data.buffer,
        data.offsetInBytes,
        data.lengthInBytes,
      );
    } finally {
      frame.image.dispose();
    }
  } finally {
    codec.dispose();
  }
}
