import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    SERPAPI_KEY: str = os.getenv("SERPAPI_KEY")
    SERPAPI_URL: str = os.getenv("SERPAPI_URL", "https://serpapi.com/search.json")
    DEFAULT_QUERY: str = os.getenv("DEFAULT_QUERY", "software engineer")
    DEFAULT_LOCATION: str = os.getenv("DEFAULT_LOCATION", "Kathmandu")
    DEFAULT_DOMAIN: str = os.getenv("DEFAULT_DOMAIN", "co.jp")
    DEFAULT_LANGUAGE: str = os.getenv("DEFAULT_LANGUAGE", "ja")
    DEFAULT_COUNTRY: str = os.getenv("DEFAULT_COUNTRY", "jp")
    BATCH_SIZE: int = int(os.getenv("BATCH_SIZE", "1000"))
    MAX_WORKERS: int = int(os.getenv("MAX_WORKERS", "10"))
    MAX_RETRIES: int = int(os.getenv("MAX_RETRIES", "3"))
    QUERY_CHAR_LIMIT: int = int(os.getenv("QUERY_CHAR_LIMIT", "150"))
    QUERY_SUFFIXES: str = os.getenv("QUERY_SUFFIXES", "求人,アルバイト,jobs,hiring")
    INPUT_PATH: str = os.getenv("INPUT_PATH", "data/input/stores.csv")
    OUTPUT_DIR: str = os.getenv("OUTPUT_DIR", "data/output")
    LOG_DIR: str = os.getenv("LOG_DIR", "data/logs")


settings = Settings()