from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    telegram_bot_token: str
    admin_user_ids: str
    channel_id: str
    openai_api_key: str
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str
    timezone: str = "Asia/Tashkent"
    database_path: str = "data/aptis_content_bot.sqlite3"
    admin_panel_username: str = ""
    admin_panel_password: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def admins(self) -> set[int]:
        return {int(x.strip()) for x in self.admin_user_ids.split(",") if x.strip()}

settings = Settings()
