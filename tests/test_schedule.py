import pytest
from datetime import datetime, timedelta
import pytz
from httpx import AsyncClient

from app.main import app
from app.models import Event, Attendee, ScheduleRequest
from app.services import (
    check_event_conflict,
    find_attendee_conflicts,
    split_cross_day_event,
    merge_overlapping_intervals,
    process_schedule_request
)


def create_datetime(year: int, month: int, day: int, hour: int, minute: int, timezone: str = 'Asia/Shanghai') -> datetime:
    tz = pytz.timezone(timezone)
    return tz.localize(datetime(year, month, day, hour, minute))


class TestEventConflictDetection:
    """测试时间冲突检测"""
    
    def test_no_conflict_separate_events(self):
        """测试不重叠的事件没有冲突"""
        event1 = Event(
            title="会议1",
            start_time=create_datetime(2026, 4, 20, 9, 0),
            end_time=create_datetime(2026, 4, 20, 10, 0)
        )
        event2 = Event(
            title="会议2",
            start_time=create_datetime(2026, 4, 20, 10, 0),
            end_time=create_datetime(2026, 4, 20, 11, 0)
        )
        
        conflict = check_event_conflict(event1, event2)
        assert conflict is None
    
    def test_full_overlap_conflict(self):
        """测试完全重叠的事件有冲突"""
        event1 = Event(
            title="会议1",
            start_time=create_datetime(2026, 4, 20, 9, 0),
            end_time=create_datetime(2026, 4, 20, 12, 0)
        )
        event2 = Event(
            title="会议2",
            start_time=create_datetime(2026, 4, 20, 10, 0),
            end_time=create_datetime(2026, 4, 20, 11, 0)
        )
        
        conflict = check_event_conflict(event1, event2)
        assert conflict is not None
        assert conflict[0] == create_datetime(2026, 4, 20, 10, 0)
        assert conflict[1] == create_datetime(2026, 4, 20, 11, 0)
    
    def test_partial_overlap_conflict(self):
        """测试部分重叠的事件有冲突"""
        event1 = Event(
            title="会议1",
            start_time=create_datetime(2026, 4, 20, 9, 0),
            end_time=create_datetime(2026, 4, 20, 11, 0)
        )
        event2 = Event(
            title="会议2",
            start_time=create_datetime(2026, 4, 20, 10, 0),
            end_time=create_datetime(2026, 4, 20, 12, 0)
        )
        
        conflict = check_event_conflict(event1, event2)
        assert conflict is not None
        assert conflict[0] == create_datetime(2026, 4, 20, 10, 0)
        assert conflict[1] == create_datetime(2026, 4, 20, 11, 0)


class TestAttendeeConflicts:
    """测试参会者个人冲突检测"""
    
    def test_attendee_with_conflicts(self):
        """测试有冲突的参会者"""
        attendee = Attendee(
            id="1",
            name="张三",
            timezone="Asia/Shanghai",
            events=[
                Event(
                    title="团队会议",
                    start_time=create_datetime(2026, 4, 20, 9, 0),
                    end_time=create_datetime(2026, 4, 20, 11, 0)
                ),
                Event(
                    title="客户沟通",
                    start_time=create_datetime(2026, 4, 20, 10, 0),
                    end_time=create_datetime(2026, 4, 20, 12, 0)
                ),
                Event(
                    title="代码评审",
                    start_time=create_datetime(2026, 4, 20, 14, 0),
                    end_time=create_datetime(2026, 4, 20, 15, 0)
                )
            ]
        )
        
        conflicts = find_attendee_conflicts(attendee)
        assert len(conflicts) == 1
        assert conflicts[0].event1.title == "团队会议"
        assert conflicts[0].event2.title == "客户沟通"
    
    def test_attendee_without_conflicts(self):
        """测试没有冲突的参会者"""
        attendee = Attendee(
            id="1",
            name="李四",
            timezone="Asia/Shanghai",
            events=[
                Event(
                    title="团队会议",
                    start_time=create_datetime(2026, 4, 20, 9, 0),
                    end_time=create_datetime(2026, 4, 20, 10, 0)
                ),
                Event(
                    title="客户沟通",
                    start_time=create_datetime(2026, 4, 20, 10, 0),
                    end_time=create_datetime(2026, 4, 20, 11, 0)
                ),
                Event(
                    title="代码评审",
                    start_time=create_datetime(2026, 4, 20, 14, 0),
                    end_time=create_datetime(2026, 4, 20, 15, 0)
                )
            ]
        )
        
        conflicts = find_attendee_conflicts(attendee)
        assert len(conflicts) == 0


class TestCrossDayEvents:
    """测试跨天会议处理"""
    
    def test_single_day_event_not_split(self):
        """测试单天事件不分割"""
        event = Event(
            title="单日会议",
            start_time=create_datetime(2026, 4, 20, 9, 0),
            end_time=create_datetime(2026, 4, 20, 17, 0)
        )
        
        split = split_cross_day_event(event)
        assert len(split) == 1
        assert split[0].start_time == event.start_time
        assert split[0].end_time == event.end_time
    
    def test_two_day_event_split(self):
        """测试两天跨天事件分割"""
        event = Event(
            title="跨天会议",
            start_time=create_datetime(2026, 4, 20, 22, 0),
            end_time=create_datetime(2026, 4, 21, 2, 0)
        )
        
        split = split_cross_day_event(event)
        assert len(split) == 2
        
        assert split[0].start_time == create_datetime(2026, 4, 20, 22, 0)
        assert split[0].end_time == create_datetime(2026, 4, 21, 0, 0)
        
        assert split[1].start_time == create_datetime(2026, 4, 21, 0, 0)
        assert split[1].end_time == create_datetime(2026, 4, 21, 2, 0)
    
    def test_three_day_event_split(self):
        """测试三天跨天事件分割"""
        event = Event(
            title="三天会议",
            start_time=create_datetime(2026, 4, 20, 10, 0),
            end_time=create_datetime(2026, 4, 22, 14, 0)
        )
        
        split = split_cross_day_event(event)
        assert len(split) == 3


class TestIntervalMerging:
    """测试区间合并"""
    
    def test_merge_overlapping_intervals(self):
        """测试合并重叠区间"""
        intervals = [
            (create_datetime(2026, 4, 20, 9, 0), create_datetime(2026, 4, 20, 11, 0)),
            (create_datetime(2026, 4, 20, 10, 0), create_datetime(2026, 4, 20, 12, 0)),
            (create_datetime(2026, 4, 20, 14, 0), create_datetime(2026, 4, 20, 15, 0)),
        ]
        
        merged = merge_overlapping_intervals(intervals)
        assert len(merged) == 2
        assert merged[0] == (create_datetime(2026, 4, 20, 9, 0), create_datetime(2026, 4, 20, 12, 0))
        assert merged[1] == (create_datetime(2026, 4, 20, 14, 0), create_datetime(2026, 4, 20, 15, 0))
    
    def test_merge_adjacent_intervals(self):
        """测试合并相邻区间"""
        intervals = [
            (create_datetime(2026, 4, 20, 9, 0), create_datetime(2026, 4, 20, 10, 0)),
            (create_datetime(2026, 4, 20, 10, 0), create_datetime(2026, 4, 20, 11, 0)),
        ]
        
        merged = merge_overlapping_intervals(intervals)
        assert len(merged) == 1
        assert merged[0] == (create_datetime(2026, 4, 20, 9, 0), create_datetime(2026, 4, 20, 11, 0))


class TestTimezoneHandling:
    """测试跨时区处理"""
    
    def test_different_timezones_conversion(self):
        """测试不同时区的时间转换"""
        shanghai_tz = pytz.timezone('Asia/Shanghai')
        ny_tz = pytz.timezone('America/New_York')
        
        shanghai_time = shanghai_tz.localize(datetime(2026, 4, 20, 10, 0))
        ny_time = ny_tz.localize(datetime(2026, 4, 19, 22, 0))
        
        shanghai_utc = shanghai_time.astimezone(pytz.UTC)
        ny_utc = ny_time.astimezone(pytz.UTC)
        
        shanghai_offset = shanghai_tz.utcoffset(shanghai_time)
        ny_offset = ny_tz.utcoffset(ny_time)
        
        assert shanghai_offset == timedelta(hours=8)
        assert ny_offset == timedelta(hours=-4)


class TestFreeSlotCalculation:
    """测试空闲区间计算"""
    
    def test_simple_free_slots(self):
        """测试简单的空闲区间计算"""
        attendees = [
            Attendee(
                id="1",
                name="张三",
                timezone="Asia/Shanghai",
                events=[
                    Event(
                        title="会议1",
                        start_time=create_datetime(2026, 4, 20, 9, 0),
                        end_time=create_datetime(2026, 4, 20, 10, 0)
                    ),
                    Event(
                        title="会议2",
                        start_time=create_datetime(2026, 4, 20, 14, 0),
                        end_time=create_datetime(2026, 4, 20, 15, 0)
                    )
                ]
            )
        ]
        
        request = ScheduleRequest(
            attendees=attendees,
            analysis_start=create_datetime(2026, 4, 20, 0, 0),
            analysis_end=create_datetime(2026, 4, 21, 0, 0),
            work_start_hour=9,
            work_end_hour=18
        )
        
        response = process_schedule_request(request)
        
        assert len(response.common_free_slots) > 0
    
    def test_no_events_full_day_free(self):
        """测试没有会议时整天都是空闲"""
        attendees = [
            Attendee(
                id="1",
                name="张三",
                timezone="Asia/Shanghai",
                events=[]
            )
        ]
        
        request = ScheduleRequest(
            attendees=attendees,
            analysis_start=create_datetime(2026, 4, 20, 0, 0),
            analysis_end=create_datetime(2026, 4, 21, 0, 0),
            work_start_hour=9,
            work_end_hour=18
        )
        
        response = process_schedule_request(request)
        
        assert len(response.common_free_slots) == 1
        assert response.common_free_slots[0].duration_minutes == 540


class TestCrossTimezoneScenarios:
    """测试跨时区场景"""
    
    def test_cross_timezone_meeting(self):
        """测试跨时区会议安排"""
        shanghai_tz = pytz.timezone('Asia/Shanghai')
        ny_tz = pytz.timezone('America/New_York')
        
        attendees = [
            Attendee(
                id="1",
                name="张三（上海）",
                timezone="Asia/Shanghai",
                events=[
                    Event(
                        title="团队会议",
                        start_time=shanghai_tz.localize(datetime(2026, 4, 20, 10, 0)),
                        end_time=shanghai_tz.localize(datetime(2026, 4, 20, 12, 0))
                    )
                ]
            ),
            Attendee(
                id="2",
                name="李四（纽约）",
                timezone="America/New_York",
                events=[
                    Event(
                        title="客户会议",
                        start_time=ny_tz.localize(datetime(2026, 4, 19, 22, 0)),
                        end_time=ny_tz.localize(datetime(2026, 4, 20, 0, 0))
                    )
                ]
            )
        ]
        
        request = ScheduleRequest(
            attendees=attendees,
            work_start_hour=9,
            work_end_hour=18
        )
        
        response = process_schedule_request(request)
        
        assert response is not None
        assert len(response.individual_conflicts) == 2


class TestCrossDayBoundaryScenarios:
    """测试跨天边界场景"""
    
    def test_cross_day_meeting_affects_two_days(self):
        """测试跨天会议影响两天"""
        attendees = [
            Attendee(
                id="1",
                name="张三",
                timezone="Asia/Shanghai",
                events=[
                    Event(
                        title="跨天会议",
                        start_time=create_datetime(2026, 4, 20, 22, 0),
                        end_time=create_datetime(2026, 4, 21, 2, 0)
                    )
                ]
            )
        ]
        
        request = ScheduleRequest(
            attendees=attendees,
            analysis_start=create_datetime(2026, 4, 20, 0, 0),
            analysis_end=create_datetime(2026, 4, 22, 0, 0),
            work_start_hour=9,
            work_end_hour=18
        )
        
        response = process_schedule_request(request)
        
        assert response is not None
        assert len(response.common_free_slots) == 2


class TestAPICalls:
    """测试 API 调用"""
    
    @pytest.mark.asyncio
    async def test_api_health_check(self):
        """测试 API 健康检查"""
        async with AsyncClient(app=app, base_url="http://test") as client:
            response = await client.get("/")
            assert response.status_code == 200
            data = response.json()
            assert "message" in data
            assert "docs" in data
    
    @pytest.mark.asyncio
    async def test_api_analyze_schedule(self):
        """测试 API 分析日程"""
        shanghai_tz = pytz.timezone('Asia/Shanghai')
        
        request_data = {
            "attendees": [
                {
                    "id": "1",
                    "name": "张三",
                    "timezone": "Asia/Shanghai",
                    "events": [
                        {
                            "title": "团队会议",
                            "start_time": shanghai_tz.localize(datetime(2026, 4, 20, 10, 0)).isoformat(),
                            "end_time": shanghai_tz.localize(datetime(2026, 4, 20, 12, 0)).isoformat()
                        },
                        {
                            "title": "客户沟通",
                            "start_time": shanghai_tz.localize(datetime(2026, 4, 20, 11, 0)).isoformat(),
                            "end_time": shanghai_tz.localize(datetime(2026, 4, 20, 13, 0)).isoformat()
                        }
                    ]
                }
            ],
            "work_start_hour": 9,
            "work_end_hour": 18
        }
        
        async with AsyncClient(app=app, base_url="http://test") as client:
            response = await client.post("/api/schedule/analyze", json=request_data)
            assert response.status_code == 200
            data = response.json()
            
            assert "individual_conflicts" in data
            assert "common_free_slots" in data
            
            assert len(data["individual_conflicts"]) == 1
            assert len(data["individual_conflicts"][0]["conflicts"]) == 1
    
    @pytest.mark.asyncio
    async def test_api_empty_attendees_error(self):
        """测试空参会者列表错误"""
        request_data = {
            "attendees": [],
            "work_start_hour": 9,
            "work_end_hour": 18
        }
        
        async with AsyncClient(app=app, base_url="http://test") as client:
            response = await client.post("/api/schedule/analyze", json=request_data)
            assert response.status_code == 400
    
    @pytest.mark.asyncio
    async def test_api_invalid_work_hours_error(self):
        """测试无效工作时间错误"""
        shanghai_tz = pytz.timezone('Asia/Shanghai')
        
        request_data = {
            "attendees": [
                {
                    "id": "1",
                    "name": "张三",
                    "timezone": "Asia/Shanghai",
                    "events": []
                }
            ],
            "work_start_hour": 18,
            "work_end_hour": 9
        }
        
        async with AsyncClient(app=app, base_url="http://test") as client:
            response = await client.post("/api/schedule/analyze", json=request_data)
            assert response.status_code == 400
