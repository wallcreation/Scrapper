# Standard library imports
from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from starlette.websockets import WebSocketState
from rich import print

# Application imports
from app.db import insert_quote
from app.utils import scrapper as run_scrapper
from app.jobs import starter, stopper, get_job
from app.log import init_logger, log_message

# Initialize FastAPI application
app = FastAPI()

# Configure CORS (Cross-Origin Resource Sharing) middleware
# This allows the API to be accessed from any origin, with any method and headers
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, replace "*" with specific allowed origins
    allow_credentials=True,  # Allows cookies to be included in requests
    allow_methods=["*"],  # Allows all HTTP methods
    allow_headers=["*"],  # Allows all headers
)

# Initialize the application logger
init_logger()

@app.post("/jobs/start")
async def start_job(data: dict):
    """
    Start a new scraping job for the specified quote topics.
    
    Args:
        data (dict): Dictionary containing 'topics' key with a list of topics to scrape
        
    Returns:
        dict: Contains the 'job_id' of the started job
    """
    log_message(f"Démarrage de la tâche pour le type de citation: {data['topics']}")
    # Start a new background job for scraping quotes with the given topics
    job_id = await starter(data["topics"], run_scrapper)
    log_message(f"Tâche démarrée avec l'ID: {job_id}")
    return {"job_id": job_id}

@app.post("/jobs/stop")
async def stop_job(data: dict):
    """
    Stop a running scraping job.
    
    Args:
        data (dict): Dictionary containing 'job_id' of the job to stop
        
    Returns:
        dict: Contains the 'job_id' of the stopped job
    """
    job = await stopper(data["job_id"])
    log_message(f"Tâche arrêtée avec l'ID: {job}")
    return {"job_id": job}

@app.websocket("/jobs/{job_id}/monitor")
async def monitor_job(websocket: WebSocket, job_id: str):
    """
    WebSocket endpoint to monitor the progress of a scraping job in real-time.
    
    Args:
        websocket (WebSocket): WebSocket connection instance
        job_id (str): The ID of the job to monitor
    """
    # Accept the WebSocket connection
    await websocket.accept()
    log_message(f"Connexion WebSocket acceptée pour la tâche {job_id}")
    # Retrieve the job information
    job = await get_job(job_id)
    if not job:
        await websocket.send_json({"type": "error", "message": "Tâche non trouvée"})
        await websocket.close()
        log_message("Tâche non trouvée", "error")
        return

    # Get the message queue for this job
    queue = job["queue"]
    
    # Continuously process messages from the queue
    while True:
        try:
            # Wait for a new message from the queue
            message = await queue.get()
            
            # Check if WebSocket is still connected
            if websocket.client_state != WebSocketState.CONNECTED:
                log_message("Connexion WebSocket perdue", "warning")
                break
                
            # Send the message to the client
            await websocket.send_json(message)
            
            # Handle different message types
            if message["type"] == "end":
                log_message(f"Fin de la tâche avec l'ID: {job_id}")
                break
                
            if message["type"] == "quote":
                # Store the scraped quote in the database
                try:
                    await insert_quote({
                        "content": message["data"]["quote"],
                        "author": message["data"]["author"],
                        "image_url": message["data"]["image_url"],
                    })
                except Exception as db_error:
                    log_message(f"Erreur lors de l'insertion de la citation: {str(db_error)}", "error")
                    
        except Exception as e:
            log_message(f"Erreur lors de la réception d'un message: {str(e)}", "error")
            break