"""Capacity guard for the two audited, synthetic M1 workloads only."""
import builtins
from contextlib import contextmanager
import ctypes
import io
import os
from pathlib import Path
import shutil
import sys

MIB = 1024**2
REPORT = 2*MIB
HOST_FLOOR = 256*MIB


def execution_count(trials, *, paired_stress=False):
    return trials * (2 if paired_stress else 1)


def check_space(root, required):
    if shutil.disk_usage(root).free < HOST_FLOOR + required:
        raise ValueError('Insufficient free disk above the 256 MiB safety floor.')


def capacity(root, mandate, dataset, total, *, check_space_now=True):
    workers = mandate.grid.workers
    if workers > min(2, total):
        raise ValueError('Select one or two workers, at most one per trial.')
    if not (os.name == 'nt' and ctypes.sizeof(ctypes.c_void_p) == 8 or sys.platform == 'linux'):
        raise ValueError('Worker memory isolation unavailable.')
    if mandate.worker_memory_mib < 512:
        raise ValueError('Allow at least 512 MiB per compute worker.')
    # Quotas cover the worker scratch files, snapshot and final session export.
    # The portal catalogue and other host processes require separate headroom.
    per_trial = (2 if dataset['row_count'] <= 180 else 8)*MIB
    required = per_trial*total + dataset['bytes'] + REPORT
    if required > mandate.storage_mib*MIB:
        raise ValueError(f'Artifact budget requires at least {required} bytes.')
    if check_space_now:
        check_space(root, required)
    if (mandate.duration_seconds - mandate.reserve_seconds)*workers < total*10:
        raise ValueError('Allow 10 worker-seconds per execution plus the report reserve.')
    return dict(workers=workers, worker_memory_bytes=mandate.worker_memory_mib*MIB,
                trial_write_bytes=per_trial, report_bytes=REPORT, reserved_bytes=required,
                external_usd='0.00', executions=execution_count(total), stress_executions=0,
                prop_executions=0, floor_bytes=HOST_FLOOR)


def isolate_worker(limit):
    """Called once in a dedicated spawn child, before admitting any trials."""
    if sys.platform == 'linux':
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
        return
    from ctypes import wintypes as win
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateJobObjectW.restype = win.HANDLE
    kernel.GetCurrentProcess.restype = win.HANDLE
    kernel.SetInformationJobObject.argtypes = [win.HANDLE, win.INT, win.LPVOID, win.DWORD]
    kernel.AssignProcessToJobObject.argtypes = [win.HANDLE, win.HANDLE]

    class Basic(ctypes.Structure):
        _fields_ = [('times', ctypes.c_int64 * 2), ('flags', win.DWORD),
                    ('working_set', ctypes.c_size_t * 2), ('processes', win.DWORD),
                    ('affinity', ctypes.c_size_t), ('priority', win.DWORD), ('scheduling', win.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [('basic', Basic), ('io', ctypes.c_uint64 * 6),
                    ('process_memory', ctypes.c_size_t), ('other', ctypes.c_size_t * 3)]

    # The worker owns this kernel handle until process exit.
    job = kernel.CreateJobObjectW(None, None)
    info = Extended()
    info.basic.flags = 0x100  # JOB_OBJECT_LIMIT_PROCESS_MEMORY
    info.process_memory = limit
    if not (job and kernel.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
            and kernel.AssignProcessToJobObject(job, kernel.GetCurrentProcess())):
        raise ctypes.WinError(ctypes.get_last_error())


@contextmanager
def bounded_output(root, allowance):
    """Charge writes by the compact Python CSV/JSON/gzip writers in one private worker."""
    original, original_io = builtins.open, io.open
    root = root.resolve()
    usage = dict(worker_written_bytes=0)

    def open_file(file, mode='r', *args, **kwargs):
        if not any(flag in mode for flag in 'wax+'):
            return original(file, mode, *args, **kwargs)
        if not Path(file).resolve().is_relative_to(root):
            raise ValueError('Unexpected session worker output path.')
        stream = original(file, mode, *args, **kwargs)
        write = stream.write

        def charge(data):
            nonlocal allowance
            size = len(data.encode('utf-8')) if isinstance(data, str) else memoryview(data).nbytes
            if isinstance(data, str) and kwargs.get('newline') is None and os.linesep == '\r\n':
                size += data.count('\n')
            if size > allowance:
                raise ValueError('Trial output quota exhausted.')
            allowance -= size
            usage['worker_written_bytes'] += size
            return write(data)

        stream.write = charge
        return stream

    try:
        check_space(root, allowance + REPORT)
        builtins.open = io.open = open_file
        yield usage
    finally:
        builtins.open, io.open = original, original_io
