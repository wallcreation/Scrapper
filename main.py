import uvicorn
from app.app import app

def main():
    """
    Run the FastAPI application using Uvicorn without auto-reload.
    """
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    main()
