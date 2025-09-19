from typing import Callable, Dict, Union
import asyncio
import uuid

# In-memory job registry. Each job is keyed by a job_id and stores:
# - queue: asyncio.Queue used to stream messages (progress, quotes, etc.)
# - event: asyncio.Event used to signal cancellation to the running task
# - task: asyncio.Task representing the background scraping coroutine
jobs: Dict[str, Dict[str, Union[asyncio.Queue, asyncio.Event, asyncio.Task]]] = {}

async def starter(quote_type: str, callback: Callable):
    """
    Create a new scraping job and start it as an asyncio Task.

    Args:
        quote_type (str): Topic slug to pass to the scraping callback.
        callback (Callable): Async function signature like
            `callback(quote_type: str, queue: asyncio.Queue, event: asyncio.Event)`.

    Returns:
        str: The generated job_id for tracking and monitoring.
    """
    job_id = str(uuid.uuid4())
    queue = asyncio.Queue()
    event = asyncio.Event()
    event.clear()
    jobs[job_id] = {
        "queue": queue,
        "event": event,
        "task": asyncio.create_task(callback(quote_type, queue, event))
    }
    return job_id

async def get_job(job_id: str):
    """
    Retrieve a job by its identifier.

    Args:
        job_id (str): The identifier returned by `starter`.

    Returns:
        dict | None: The job dict containing `queue`, `event`, and `task`, or None if not found.
    """
    if job_id not in jobs:
        return None
    return jobs[job_id]

async def stopper(job_id: str):
    """
    Signal cancellation for a running job and remove it from the registry.

    The cancellation is signaled by setting the job's asyncio.Event, which the
    running task is expected to check periodically and exit gracefully.

    Args:
        job_id (str): The job identifier to stop.

    Returns:
        str | None: The job_id if a running job was stopped and removed, otherwise None.
    """
    if job_id not in jobs:
        return None

    if jobs[job_id]["event"].is_set():
        return None

    jobs[job_id]["event"].set()

    del jobs[job_id]
    return job_id
