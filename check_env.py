import sys
import os
import pandas as pd 
import numpy as np
import fastapi
import httpx
from dotenv import load_dotenv

load_dotenv()

print("Python  :", sys.version.split()[0])
print("pandas  :", pd.__version__)
print("numpy   :", np.__version__)
print("fastapi :", fastapi.__version__)
print("httpx   :", httpx.__version__)
print("API key loaded:", bool(os.getenv("MISTRAL_API_KEY")))
from pathlib import Path
text=Path(".gitignore").read_text()
print("env in .gitignore",".env" in text)