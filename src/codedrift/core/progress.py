from contextvars import ContextVar


progress_callback = ContextVar(
    "codedrift_progress_callback",
    default=None,
)


def emit_progress(stage, message, completed=None, total=None):

    check_cancelled()
    callback = progress_callback.get()

    if callback is None:
        return

    callback({
        "stage": stage,
        "message": message,
        "completed": completed,
        "total": total,
    })


class ScanCancelled(Exception):
    pass


cancel_callback = ContextVar(
    "codedrift_cancel_callback",
    default=None
)


def check_cancelled():
    callback = cancel_callback.get()
    if callback is not None and callback():
        raise ScanCancelled()
