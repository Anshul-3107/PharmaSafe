"""
Shared image validation, MD5 + 2D-DCT 64-bit perceptual pHash deduplication,
and cluster-aware train/val/test splitting utilities.
Pure PIL + NumPy (no extra dependencies required).
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

# Precompute 32x32 -> 8x8 Type-II DCT basis matrix for fast pure-NumPy pHash
_N = 32
_K = 8
_n_idx = np.arange(_N, dtype=np.float32)[None, :]
_k_idx = np.arange(_K, dtype=np.float32)[:, None]
_DCT_MAT = np.cos(np.pi * (2.0 * _n_idx + 1.0) * _k_idx / (2.0 * _N)).astype(np.float32)


def _compute_dct_phash(gray_32x32: np.ndarray) -> int:
    """Computes a 64-bit DCT perceptual hash (median-thresholded 8x8 low-freq block)."""
    dct = _DCT_MAT @ gray_32x32 @ _DCT_MAT.T  # shape (8, 8)
    # Exclude DC term [0, 0] from median threshold so lighting/brightness doesn't dominate
    ac = dct.flatten()[1:]
    med = float(np.median(ac))
    bits = (dct.flatten() > med)
    phash_int = 0
    for b in bits:
        phash_int = (phash_int << 1) | int(b)
    return phash_int


def inspect_image_and_hashes(path: Path, min_side: int = 64) -> dict | None:
    """
    Validates readability & minimum resolution, and computes MD5 + 64-bit DCT pHash.
    Returns None if unreadable or smaller than min_side.
    """
    try:
        raw_bytes = path.read_bytes()
        md5 = hashlib.md5(raw_bytes).hexdigest()
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im)
            w, h = im.size
            if min(w, h) < min_side:
                return None
            gray = im.convert("L").resize((_N, _N), Image.Resampling.BILINEAR)
            arr = np.asarray(gray, dtype=np.float32)
            phash = _compute_dct_phash(arr)
            return {
                "width": int(w),
                "height": int(h),
                "md5": md5,
                "phash": phash,
            }
    except Exception:
        return None


def batch_inspect_images(paths: list[Path], min_side: int = 64, max_workers: int = 8) -> list[dict | None]:
    """Parallel image inspection & hashing using threads (PIL releases GIL on decode)."""
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        return list(pool.map(lambda p: inspect_image_and_hashes(p, min_side=min_side), paths))


class UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))
        self.rank = [0] * n

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1


def cluster_near_duplicates(
    records: list[dict],
    max_hamming: int = 3,
    min_bit_entropy: int = 8,
) -> list[int]:
    """
    Clusters records by:
      1) Exact MD5 match
      2) 64-bit DCT pHash with Hamming distance <= max_hamming (for max_hamming <= 4),
         skipping degenerate flat/low-entropy hashes (bit popcount < min_bit_entropy or > 64-min_bit_entropy).
    """
    n = len(records)
    uf = UnionFind(n)

    # 1. Exact MD5
    md5_seen: dict[str, int] = {}
    for idx, rec in enumerate(records):
        m = rec["md5"]
        if m in md5_seen:
            uf.union(idx, md5_seen[m])
        else:
            md5_seen[m] = idx

    # 2. 5-band pigeonhole index for 64-bit DCT pHash (exact for max_hamming <= 4)
    masks = [
        (0, (1 << 13) - 1),
        (13, (1 << 13) - 1),
        (26, (1 << 13) - 1),
        (39, (1 << 13) - 1),
        (52, (1 << 12) - 1),
    ]
    buckets: list[dict[int, list[int]]] = [defaultdict(list) for _ in range(5)]

    for idx, rec in enumerate(records):
        h = rec["phash"]
        pop = h.bit_count()
        if pop < min_bit_entropy or pop > (64 - min_bit_entropy):
            continue
        checked: set[int] = set()
        for band_idx, (shift, mask) in enumerate(masks):
            key = (h >> shift) & mask
            for cand in buckets[band_idx][key]:
                if cand in checked:
                    continue
                checked.add(cand)
                if (h ^ records[cand]["phash"]).bit_count() <= max_hamming:
                    uf.union(idx, cand)
            buckets[band_idx][key].append(idx)

    root_to_cid: dict[int, int] = {}
    cluster_ids = []
    for idx in range(n):
        r = uf.find(idx)
        if r not in root_to_cid:
            root_to_cid[r] = len(root_to_cid)
        cluster_ids.append(root_to_cid[r])
    return cluster_ids


def build_split_groups(
    dedup_cluster_ids: list[int],
    subject_keys: list[str | None],
) -> list[int]:
    """
    Merges visual-duplicate cluster IDs with subject/patient keys so that:
      - Visual duplicates are never separated across splits
      - Different photos from the same Subject_ID stay in the same split
        even if they show different conditions.
    """
    n = len(dedup_cluster_ids)
    uf = UnionFind(n)

    c_seen: dict[int, int] = {}
    s_seen: dict[str, int] = {}
    for idx in range(n):
        cid = dedup_cluster_ids[idx]
        if cid in c_seen:
            uf.union(idx, c_seen[cid])
        else:
            c_seen[cid] = idx

        skey = subject_keys[idx]
        if skey:
            if skey in s_seen:
                uf.union(idx, s_seen[skey])
            else:
                s_seen[skey] = idx

    root_to_gid: dict[int, int] = {}
    group_ids = []
    for idx in range(n):
        r = uf.find(idx)
        if r not in root_to_gid:
            root_to_gid[r] = len(root_to_gid)
        group_ids.append(root_to_gid[r])
    return group_ids
