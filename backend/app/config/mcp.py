from pydantic_settings import BaseSettings, SettingsConfigDict


class McpSettings(BaseSettings):
    # The MCP server (Streamable HTTP, under /mcp). Off: nothing is mounted.
    MCP_ENABLED: bool = True
    # The longest `run_task` may wait for a task to finish before giving back its id (a task keeps
    # running either way).
    MCP_MAX_WAIT_SECONDS: int = 60

    model_config = SettingsConfigDict(
        case_sensitive=True, env_file=(".env", ".env.local"), extra="ignore"
    )
