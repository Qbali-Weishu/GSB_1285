from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class Event(BaseModel):
    title: str = Field(..., description="会议/事件标题")
    start_time: datetime = Field(..., description="开始时间（带时区）")
    end_time: datetime = Field(..., description="结束时间（带时区）")


class Attendee(BaseModel):
    id: str = Field(..., description="参会者唯一标识")
    name: str = Field(..., description="参会者姓名")
    timezone: str = Field(..., description="参会者时区，如 'Asia/Shanghai', 'America/New_York'")
    events: List[Event] = Field(default_factory=list, description="参会者的日程安排列表")


class Conflict(BaseModel):
    event1: Event = Field(..., description="冲突的第一个事件")
    event2: Event = Field(..., description="冲突的第二个事件")
    overlap_start: datetime = Field(..., description="冲突开始时间")
    overlap_end: datetime = Field(..., description="冲突结束时间")


class AttendeeConflicts(BaseModel):
    attendee_id: str = Field(..., description="参会者ID")
    attendee_name: str = Field(..., description="参会者姓名")
    conflicts: List[Conflict] = Field(default_factory=list, description="该参会者的时间冲突列表")


class FreeSlot(BaseModel):
    start_time: datetime = Field(..., description="空闲区间开始时间")
    end_time: datetime = Field(..., description="空闲区间结束时间")
    duration_minutes: int = Field(..., description="空闲时长（分钟）")


class ScheduleRequest(BaseModel):
    attendees: List[Attendee] = Field(..., description="参会者列表及其日程安排")
    analysis_start: Optional[datetime] = Field(None, description="分析的起始时间（默认取所有日程中最早的日期）")
    analysis_end: Optional[datetime] = Field(None, description="分析的结束时间（默认取所有日程中最晚的日期）")
    work_start_hour: int = Field(default=9, description="工作开始时间（小时，24小时制）")
    work_end_hour: int = Field(default=18, description="工作结束时间（小时，24小时制）")
    reference_timezone: str = Field(default='UTC', description="计算工作时段的参考时区，如 'Asia/Shanghai', 'America/New_York'")


class ScheduleResponse(BaseModel):
    individual_conflicts: List[AttendeeConflicts] = Field(..., description="每个参会者的个人时间冲突列表")
    common_free_slots: List[FreeSlot] = Field(..., description="所有参会者的共同空闲区间（工作时段内）")
    work_start_hour: int = Field(..., description="工作开始时间")
    work_end_hour: int = Field(..., description="工作结束时间")
    reference_timezone: str = Field(..., description="计算工作时段的参考时区")
    analysis_start: datetime = Field(..., description="实际分析的起始时间")
    analysis_end: datetime = Field(..., description="实际分析的结束时间")
