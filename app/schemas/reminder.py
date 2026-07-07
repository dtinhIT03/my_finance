from datetime import date, time

from pydantic import BaseModel

from app.models.enums import DailyCheckInStatus


class DailyCheckInInput(BaseModel):
    checkin_date: date
    status: DailyCheckInStatus = DailyCheckInStatus.NO_SPEND


class PushSubscriptionInput(BaseModel):
    endpoint: str
    p256dh: str
    auth: str
    enabled: bool = True
    reminder_time: time
    timezone: str = "Asia/Ho_Chi_Minh"


class ReminderPreferenceInput(BaseModel):
    endpoint: str
    enabled: bool = True
    reminder_time: time
    timezone: str = "Asia/Ho_Chi_Minh"
