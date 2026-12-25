"""Wait for the engine's idle work from this process without losing its wake-up.

waitUntilAllIdlesDispatched queues a lowest-priority task from a UNO thread and waits
for it. The engine's main thread can enter GetMessage just before it notices that task,
and then sleeps until any other window message arrives. On a quiet desktop that made a
document menu, a save or a close wait for a mouse movement or for the engine timeout.
An empty message makes the main loop look at its task list again and changes nothing else.
"""
import ctypes
import threading

WM_NULL = 0
main_thread = 0


def track_window(hwnd):
    global main_thread
    main_thread = ctypes.windll.user32.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), None)


def nudge(finished, interval=0.05):
    while not finished.wait(interval):
        ctypes.windll.user32.PostThreadMessageW(main_thread, WM_NULL, 0, 0)


def settle(toolkit):
    """Process pending engine events and idle work."""
    toolkit.reschedule()
    finished = threading.Event()
    if main_thread:
        threading.Thread(target=nudge, args=(finished,), daemon=True).start()
    try:
        toolkit.waitUntilAllIdlesDispatched()
    finally:
        finished.set()
