"""Run FAISS separately because its macOS wheel and Torch bundle different libomp builds.

One worker per selected index. After a startup line, send batches of float32
feature vectors preceded by a little-endian 32-bit row count. Replies contain
the same number of vectors. EOF ends the session. No audio is written to disk.
"""
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np


def retrieve(index, query):
    distance, ids, matches = index.search_and_reconstruct(query, min(8, index.ntotal))
    # Sparse IVF probes can miss neighbours. Invalid rows may contain NaNs.
    valid = (ids >= 0) & np.isfinite(distance)
    matches[~valid] = 0
    weights = np.where(valid, np.maximum(distance.astype(np.float64), 1e-8) ** -2, 0)
    weights /= np.maximum(weights.sum(axis=1, keepdims=True), 1e-30)
    result = np.einsum("ij,ijk->ik", weights.astype(np.float32), matches)
    result[~valid.any(axis=1)] = query[~valid.any(axis=1)]
    return result


def serve(path, dimension):
    import faiss
    faiss.omp_set_num_threads(1)
    try:
        index = faiss.read_index(path)
        if (index.d != dimension or index.metric_type != faiss.METRIC_L2
                or not index.ntotal or not index.is_trained):
            raise ValueError(f"Select a populated {dimension}-dimensional L2 .index for this model.")
    except Exception as exc:
        print(str(exc).replace("\n", " ")[:500], flush=True)
        return
    reader, writer = sys.stdin.buffer, sys.stdout.buffer
    print("OK", flush=True)
    while header := reader.read(4):
        rows, = struct.unpack("<I", header)
        query = np.frombuffer(reader.read(rows * dimension * 4), dtype=np.float32)
        result = retrieve(index, query.reshape(rows, dimension))
        writer.write(result.tobytes())
        writer.flush()


class Retrieval:
    def __init__(self, path, version):
        self.dimension = 256 if version == "v1" else 768
        self.worker = subprocess.Popen(
            [sys.executable, "-I", str(Path(__file__).resolve()), str(path), str(self.dimension)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        )
        status = self.worker.stdout.readline().decode(errors="replace").strip()
        if status != "OK":
            self.close()
            raise ValueError(status or "Could not start the FAISS worker. Check the index and installation.")

    def mix(self, feats, amount):
        import torch
        query = np.ascontiguousarray(feats[0].cpu().numpy(), dtype=np.float32)
        if query.ndim != 2 or query.shape[1] != self.dimension:
            raise ValueError("Voice features and index dimensions do not match.")
        try:
            self.worker.stdin.write(struct.pack("<I", len(query)))
            self.worker.stdin.write(query.tobytes())
            self.worker.stdin.flush()
            data = self.worker.stdout.read(query.nbytes)
        except BrokenPipeError:
            data = b""
        if len(data) != query.nbytes:
            raise ValueError("FAISS search failed. Clear the index or use a matching RVC index.")
        result = np.frombuffer(data, dtype=np.float32).copy().reshape(query.shape)
        return torch.lerp(feats, torch.from_numpy(result).to(feats.device)[None], amount)

    def close(self):
        if self.worker.stdin.closed:
            return
        try:
            self.worker.stdin.close()
        except BrokenPipeError:
            pass
        self.worker.stdout.close()
        try:
            self.worker.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.worker.kill()
            self.worker.wait()


if __name__ == "__main__":
    serve(sys.argv[1], int(sys.argv[2]))
