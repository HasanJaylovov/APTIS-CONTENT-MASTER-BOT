from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    telegram_bot_token: str
    admin_user_ids: str
    channel_id: str
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    timezone: str = "Asia/Tashkent"
    database_path: str = "data/aptis_content_bot.sqlite3"
    admin_panel_username: str = ""
    admin_panel_password: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def admins(self) -> set[int]:
        return {int(x.strip()) for x in self.admin_user_ids.split(",") if x.strip()}


settings = Settings()
