#!/usr/bin/env python3
"""严格验证日程安排分析逻辑的测试脚本"""

from datetime import datetime, timedelta, time
import pytz

from app.models import Event, Attendee, ScheduleRequest
from app.services import (
    check_event_conflict,
    find_attendee_conflicts,
    split_cross_day_event,
    merge_overlapping_intervals,
    process_schedule_request
)


def create_dt(year: int, month: int, day: int, hour: int, minute: int, tz: str = 'Asia/Shanghai') -> datetime:
    return pytz.timezone(tz).localize(datetime(year, month, day, hour, minute))


def assert_dt_equal(actual: datetime, expected: datetime, msg: str):
    actual_utc = actual.astimezone(pytz.UTC)
    expected_utc = expected.astimezone(pytz.UTC)
    assert actual_utc == expected_utc, f"{msg}: 实际 {actual} (UTC: {actual_utc}) != 期望 {expected} (UTC: {expected_utc})"


def test_event_conflict_detection_strict():
    """测试1: 时间冲突检测 - 严格版"""
    
    event1 = Event(
        title="会议1",
        start_time=create_dt(2026, 4, 20, 9, 0),
        end_time=create_dt(2026, 4, 20, 10, 0)
    )
    event2 = Event(
        title="会议2",
        start_time=create_dt(2026, 4, 20, 10, 0),
        end_time=create_dt(2026, 4, 20, 11, 0)
    )
    
    conflict = check_event_conflict(event1, event2)
    assert conflict is None, "边界不重叠的事件不应该有冲突"
    
    event3 = Event(
        title="会议3",
        start_time=create_dt(2026, 4, 20, 9, 0),
        end_time=create_dt(2026, 4, 20, 12, 0)
    )
    event4 = Event(
        title="会议4",
        start_time=create_dt(2026, 4, 20, 10, 0),
        end_time=create_dt(2026, 4, 20, 11, 0)
    )
    
    conflict = check_event_conflict(event3, event4)
    assert conflict is not None, "完全重叠的事件应该有冲突"
    
    assert_dt_equal(conflict[0], create_dt(2026, 4, 20, 10, 0), "冲突开始时间")
    assert_dt_equal(conflict[1], create_dt(2026, 4, 20, 11, 0), "冲突结束时间")
    
    event5 = Event(
        title="会议5",
        start_time=create_dt(2026, 4, 20, 9, 0),
        end_time=create_dt(2026, 4, 20, 11, 0)
    )
    event6 = Event(
        title="会议6",
        start_time=create_dt(2026, 4, 20, 10, 0),
        end_time=create_dt(2026, 4, 20, 12, 0)
    )
    
    conflict = check_event_conflict(event5, event6)
    assert conflict is not None, "部分重叠的事件应该有冲突"
    assert_dt_equal(conflict[0], create_dt(2026, 4, 20, 10, 0), "部分重叠冲突开始时间")
    assert_dt_equal(conflict[1], create_dt(2026, 4, 20, 11, 0), "部分重叠冲突结束时间")
    
    print("✓ 测试1通过: 时间冲突检测")


def test_attendee_conflicts_strict():
    """测试2: 参会者个人冲突检测 - 严格版"""
    
    attendee_with_conflict = Attendee(
        id="1",
        name="张三",
        timezone="Asia/Shanghai",
        events=[
            Event(
                title="团队会议",
                start_time=create_dt(2026, 4, 20, 9, 0),
                end_time=create_dt(2026, 4, 20, 11, 0)
            ),
            Event(
                title="客户沟通",
                start_time=create_dt(2026, 4, 20, 10, 0),
                end_time=create_dt(2026, 4, 20, 12, 0)
            ),
            Event(
                title="代码评审",
                start_time=create_dt(2026, 4, 20, 14, 0),
                end_time=create_dt(2026, 4, 20, 15, 0)
            )
        ]
    )
    
    conflicts = find_attendee_conflicts(attendee_with_conflict)
    assert len(conflicts) == 1, f"应该检测到1个冲突，但检测到 {len(conflicts)} 个"
    
    conflict = conflicts[0]
    assert conflict.event1.title == "团队会议", f"冲突事件1标题错误: {conflict.event1.title}"
    assert conflict.event2.title == "客户沟通", f"冲突事件2标题错误: {conflict.event2.title}"
    
    assert_dt_equal(conflict.overlap_start, create_dt(2026, 4, 20, 10, 0), "重叠开始时间")
    assert_dt_equal(conflict.overlap_end, create_dt(2026, 4, 20, 11, 0), "重叠结束时间")
    
    attendee_without_conflict = Attendee(
        id="2",
        name="李四",
        timezone="Asia/Shanghai",
        events=[
            Event(
                title="团队会议",
                start_time=create_dt(2026, 4, 20, 9, 0),
                end_time=create_dt(2026, 4, 20, 10, 0)
            ),
            Event(
                title="客户沟通",
                start_time=create_dt(2026, 4, 20, 10, 0),
                end_time=create_dt(2026, 4, 20, 11, 0)
            )
        ]
    )
    
    conflicts = find_attendee_conflicts(attendee_without_conflict)
    assert len(conflicts) == 0, f"不应该有冲突，但检测到 {len(conflicts)} 个"
    
    print("✓ 测试2通过: 参会者个人冲突检测")


def test_cross_day_events_strict():
    """测试3: 跨天会议处理 - 严格版"""
    
    single_day_event = Event(
        title="单日会议",
        start_time=create_dt(2026, 4, 20, 9, 0),
        end_time=create_dt(2026, 4, 20, 17, 0)
    )
    
    split = split_cross_day_event(single_day_event)
    assert len(split) == 1, f"单日事件不应该分割，但分割为 {len(split)} 个"
    assert_dt_equal(split[0].start_time, create_dt(2026, 4, 20, 9, 0), "单天事件开始时间")
    assert_dt_equal(split[0].end_time, create_dt(2026, 4, 20, 17, 0), "单天事件结束时间")
    
    two_day_event = Event(
        title="跨天会议",
        start_time=create_dt(2026, 4, 20, 22, 0),
        end_time=create_dt(2026, 4, 21, 2, 0)
    )
    
    split = split_cross_day_event(two_day_event)
    assert len(split) == 2, f"两天事件应该分割为2个，但分割为 {len(split)} 个"
    
    assert_dt_equal(split[0].start_time, create_dt(2026, 4, 20, 22, 0), "跨天事件第一天开始时间")
    assert_dt_equal(split[0].end_time, create_dt(2026, 4, 21, 0, 0), "跨天事件第一天结束时间")
    
    assert_dt_equal(split[1].start_time, create_dt(2026, 4, 21, 0, 0), "跨天事件第二天开始时间")
    assert_dt_equal(split[1].end_time, create_dt(2026, 4, 21, 2, 0), "跨天事件第二天结束时间")
    
    three_day_event = Event(
        title="三天会议",
        start_time=create_dt(2026, 4, 20, 10, 0),
        end_time=create_dt(2026, 4, 22, 14, 0)
    )
    
    split = split_cross_day_event(three_day_event)
    assert len(split) == 3, f"三天事件应该分割为3个，但分割为 {len(split)} 个"
    
    assert_dt_equal(split[0].start_time, create_dt(2026, 4, 20, 10, 0), "三天事件第一天开始时间")
    assert_dt_equal(split[0].end_time, create_dt(2026, 4, 21, 0, 0), "三天事件第一天结束时间")
    
    assert_dt_equal(split[1].start_time, create_dt(2026, 4, 21, 0, 0), "三天事件第二天开始时间")
    assert_dt_equal(split[1].end_time, create_dt(2026, 4, 22, 0, 0), "三天事件第二天结束时间")
    
    assert_dt_equal(split[2].start_time, create_dt(2026, 4, 22, 0, 0), "三天事件第三天开始时间")
    assert_dt_equal(split[2].end_time, create_dt(2026, 4, 22, 14, 0), "三天事件第三天结束时间")
    
    print("✓ 测试3通过: 跨天会议处理")


def test_interval_merging_strict():
    """测试4: 区间合并 - 严格版"""
    
    intervals = [
        (create_dt(2026, 4, 20, 9, 0), create_dt(2026, 4, 20, 11, 0)),
        (create_dt(2026, 4, 20, 10, 0), create_dt(2026, 4, 20, 12, 0)),
        (create_dt(2026, 4, 20, 14, 0), create_dt(2026, 4, 20, 15, 0)),
    ]
    
    merged = merge_overlapping_intervals(intervals)
    assert len(merged) == 2, f"应该合并为2个区间，但合并为 {len(merged)} 个"
    
    assert_dt_equal(merged[0][0], create_dt(2026, 4, 20, 9, 0), "第一个合并区间开始时间")
    assert_dt_equal(merged[0][1], create_dt(2026, 4, 20, 12, 0), "第一个合并区间结束时间")
    
    assert_dt_equal(merged[1][0], create_dt(2026, 4, 20, 14, 0), "第二个合并区间开始时间")
    assert_dt_equal(merged[1][1], create_dt(2026, 4, 20, 15, 0), "第二个合并区间结束时间")
    
    adjacent_intervals = [
        (create_dt(2026, 4, 20, 9, 0), create_dt(2026, 4, 20, 10, 0)),
        (create_dt(2026, 4, 20, 10, 0), create_dt(2026, 4, 20, 11, 0)),
    ]
    
    merged = merge_overlapping_intervals(adjacent_intervals)
    assert len(merged) == 1, f"相邻区间应该合并为1个，但合并为 {len(merged)} 个"
    
    assert_dt_equal(merged[0][0], create_dt(2026, 4, 20, 9, 0), "相邻合并区间开始时间")
    assert_dt_equal(merged[0][1], create_dt(2026, 4, 20, 11, 0), "相邻合并区间结束时间")
    
    print("✓ 测试4通过: 区间合并")


def test_free_slot_no_events_strict():
    """测试5.1: 没有会议时的空闲区间 - 严格版"""
    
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
        analysis_start=create_dt(2026, 4, 20, 0, 0),
        analysis_end=create_dt(2026, 4, 21, 0, 0),
        work_start_hour=9,
        work_end_hour=18,
        reference_timezone='Asia/Shanghai'
    )
    
    response = process_schedule_request(request)
    
    assert len(response.common_free_slots) == 1, f"没有会议时应该有1个空闲区间，但有 {len(response.common_free_slots)} 个"
    
    slot = response.common_free_slots[0]
    assert_dt_equal(slot.start_time, create_dt(2026, 4, 20, 9, 0), "空闲区间开始时间")
    assert_dt_equal(slot.end_time, create_dt(2026, 4, 20, 18, 0), "空闲区间结束时间")
    assert slot.duration_minutes == 540, f"工作时长应该是540分钟(9小时)，但实际是 {slot.duration_minutes} 分钟"
    
    print("✓ 测试5.1通过: 没有会议时的空闲区间")


def test_free_slot_with_events_strict():
    """测试5.2: 有会议时的空闲区间 - 严格版
    
    场景：
    - 工作时间：9:00 - 18:00
    - 会议1：9:00 - 10:00（工作时间开始就是会议）
    - 会议2：14:00 - 15:00
    
    空闲区间应该是：
    1. 10:00 - 14:00（4小时 = 240分钟）
    2. 15:00 - 18:00（3小时 = 180分钟）
    """
    
    attendees = [
        Attendee(
            id="1",
            name="张三",
            timezone="Asia/Shanghai",
            events=[
                Event(
                    title="会议1",
                    start_time=create_dt(2026, 4, 20, 9, 0),
                    end_time=create_dt(2026, 4, 20, 10, 0)
                ),
                Event(
                    title="会议2",
                    start_time=create_dt(2026, 4, 20, 14, 0),
                    end_time=create_dt(2026, 4, 20, 15, 0)
                )
            ]
        )
    ]
    
    request = ScheduleRequest(
        attendees=attendees,
        analysis_start=create_dt(2026, 4, 20, 0, 0),
        analysis_end=create_dt(2026, 4, 21, 0, 0),
        work_start_hour=9,
        work_end_hour=18,
        reference_timezone='Asia/Shanghai'
    )
    
    response = process_schedule_request(request)
    
    assert len(response.common_free_slots) == 2, f"应该有2个空闲区间，但有 {len(response.common_free_slots)} 个"
    
    slot1 = response.common_free_slots[0]
    assert_dt_equal(slot1.start_time, create_dt(2026, 4, 20, 10, 0), "第一个空闲区间开始时间")
    assert_dt_equal(slot1.end_time, create_dt(2026, 4, 20, 14, 0), "第一个空闲区间结束时间")
    assert slot1.duration_minutes == 240, f"第一个空闲区间应该是240分钟，但实际是 {slot1.duration_minutes} 分钟"
    
    slot2 = response.common_free_slots[1]
    assert_dt_equal(slot2.start_time, create_dt(2026, 4, 20, 15, 0), "第二个空闲区间开始时间")
    assert_dt_equal(slot2.end_time, create_dt(2026, 4, 20, 18, 0), "第二个空闲区间结束时间")
    assert slot2.duration_minutes == 180, f"第二个空闲区间应该是180分钟，但实际是 {slot2.duration_minutes} 分钟"
    
    print("✓ 测试5.2通过: 有会议时的空闲区间")


def test_cross_timezone_strict():
    """测试6: 跨时区场景 - 严格版"""
    
    shanghai_tz = pytz.timezone('Asia/Shanghai')
    ny_tz = pytz.timezone('America/New_York')
    
    shanghai_10am = shanghai_tz.localize(datetime(2026, 4, 20, 10, 0))
    shanghai_12pm = shanghai_tz.localize(datetime(2026, 4, 20, 12, 0))
    
    ny_10pm = ny_tz.localize(datetime(2026, 4, 19, 22, 0))
    ny_12am = ny_tz.localize(datetime(2026, 4, 20, 0, 0))
    
    shanghai_10am_utc = shanghai_10am.astimezone(pytz.UTC)
    ny_10pm_utc = ny_10pm.astimezone(pytz.UTC)
    
    assert shanghai_10am_utc == ny_10pm_utc, f"上海10:00和纽约22:00应该是同一个UTC时间: {shanghai_10am_utc} vs {ny_10pm_utc}"
    
    attendees = [
        Attendee(
            id="1",
            name="张三（上海）",
            timezone="Asia/Shanghai",
            events=[
                Event(
                    title="团队会议",
                    start_time=shanghai_10am,
                    end_time=shanghai_12pm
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
                    start_time=ny_10pm,
                    end_time=ny_12am
                )
            ]
        )
    ]
    
    request = ScheduleRequest(
        attendees=attendees,
        work_start_hour=9,
        work_end_hour=18,
        reference_timezone='Asia/Shanghai'
    )
    
    response = process_schedule_request(request)
    
    assert len(response.individual_conflicts) == 2, f"应该有2个参会者的冲突信息，但有 {len(response.individual_conflicts)} 个"
    
    assert response.individual_conflicts[0].attendee_id == "1", f"第一个参会者ID错误: {response.individual_conflicts[0].attendee_id}"
    assert response.individual_conflicts[0].attendee_name == "张三（上海）", f"第一个参会者姓名错误: {response.individual_conflicts[0].attendee_name}"
    assert len(response.individual_conflicts[0].conflicts) == 0, f"张三不应该有个人冲突"
    
    assert response.individual_conflicts[1].attendee_id == "2", f"第二个参会者ID错误: {response.individual_conflicts[1].attendee_id}"
    assert response.individual_conflicts[1].attendee_name == "李四（纽约）", f"第二个参会者姓名错误: {response.individual_conflicts[1].attendee_name}"
    assert len(response.individual_conflicts[1].conflicts) == 0, f"李四不应该有个人冲突"
    
    assert response.reference_timezone == 'Asia/Shanghai', f"参考时区错误: {response.reference_timezone}"
    assert response.work_start_hour == 9, f"工作开始时间错误: {response.work_start_hour}"
    assert response.work_end_hour == 18, f"工作结束时间错误: {response.work_end_hour}"
    
    free_slots = response.common_free_slots
    print(f"共 {len(free_slots)} 个空闲区间:")
    for i, slot in enumerate(free_slots):
        print(f"  区间{i+1}: {slot.start_time} ~ {slot.end_time} ({slot.duration_minutes}分钟)")
    
    shanghai_9am = shanghai_tz.localize(datetime(2026, 4, 20, 9, 0))
    shanghai_10am = shanghai_tz.localize(datetime(2026, 4, 20, 10, 0))
    shanghai_12pm = shanghai_tz.localize(datetime(2026, 4, 20, 12, 0))
    shanghai_6pm = shanghai_tz.localize(datetime(2026, 4, 20, 18, 0))
    
    shanghai_9am_utc = shanghai_9am.astimezone(pytz.UTC)
    shanghai_10am_utc = shanghai_10am.astimezone(pytz.UTC)
    shanghai_12pm_utc = shanghai_12pm.astimezone(pytz.UTC)
    shanghai_6pm_utc = shanghai_6pm.astimezone(pytz.UTC)
    
    print(f"\n验证时间段:")
    print(f"  工作时段 (上海): 09:00 ~ 18:00")
    print(f"  张三繁忙 (上海): 10:00 ~ 12:00 (UTC: {shanghai_10am_utc} ~ {shanghai_12pm_utc})")
    print(f"  李四繁忙 (纽约): 22:00 ~ 00:00 = 上海 10:00 ~ 12:00 (UTC: {ny_10pm_utc} ~ {ny_12am.astimezone(pytz.UTC)})")
    print(f"  共同繁忙时段: 10:00 ~ 12:00")
    print(f"  空闲时段应该是: 09:00-10:00 和 12:00-18:00")
    
    assert len(free_slots) == 2, f"应该有2个空闲区间，但有 {len(free_slots)} 个"
    
    slot1 = free_slots[0]
    slot1_start_utc = slot1.start_time.astimezone(pytz.UTC)
    slot1_end_utc = slot1.end_time.astimezone(pytz.UTC)
    
    print(f"\n验证第一个空闲区间:")
    print(f"  期望: 09:00 ~ 10:00 (UTC: {shanghai_9am_utc} ~ {shanghai_10am_utc})")
    print(f"  实际: {slot1.start_time} ~ {slot1.end_time} (UTC: {slot1_start_utc} ~ {slot1_end_utc})")
    print(f"  时长: {slot1.duration_minutes} 分钟 (期望: 60 分钟)")
    
    assert slot1_start_utc == shanghai_9am_utc, f"第一个空闲区间开始时间错误: {slot1.start_time}"
    assert slot1_end_utc == shanghai_10am_utc, f"第一个空闲区间结束时间错误: {slot1.end_time}"
    assert slot1.duration_minutes == 60, f"第一个空闲区间应该是60分钟，但实际是 {slot1.duration_minutes} 分钟"
    
    slot2 = free_slots[1]
    slot2_start_utc = slot2.start_time.astimezone(pytz.UTC)
    slot2_end_utc = slot2.end_time.astimezone(pytz.UTC)
    
    print(f"\n验证第二个空闲区间:")
    print(f"  期望: 12:00 ~ 18:00 (UTC: {shanghai_12pm_utc} ~ {shanghai_6pm_utc})")
    print(f"  实际: {slot2.start_time} ~ {slot2.end_time} (UTC: {slot2_start_utc} ~ {slot2_end_utc})")
    print(f"  时长: {slot2.duration_minutes} 分钟 (期望: 360 分钟)")
    
    assert slot2_start_utc == shanghai_12pm_utc, f"第二个空闲区间开始时间错误: {slot2.start_time}"
    assert slot2_end_utc == shanghai_6pm_utc, f"第二个空闲区间结束时间错误: {slot2.end_time}"
    assert slot2.duration_minutes == 360, f"第二个空闲区间应该是360分钟，但实际是 {slot2.duration_minutes} 分钟"
    
    print("✓ 测试6通过: 跨时区场景")


def test_cross_day_boundary_strict():
    """测试7: 跨天边界场景 - 严格版"""
    
    attendees = [
        Attendee(
            id="1",
            name="张三",
            timezone="Asia/Shanghai",
            events=[
                Event(
                    title="跨天会议",
                    start_time=create_dt(2026, 4, 20, 22, 0),
                    end_time=create_dt(2026, 4, 21, 2, 0)
                )
            ]
        )
    ]
    
    request = ScheduleRequest(
        attendees=attendees,
        analysis_start=create_dt(2026, 4, 20, 0, 0),
        analysis_end=create_dt(2026, 4, 22, 0, 0),
        work_start_hour=9,
        work_end_hour=18,
        reference_timezone='Asia/Shanghai'
    )
    
    response = process_schedule_request(request)
    
    assert response.reference_timezone == 'Asia/Shanghai', f"参考时区错误: {response.reference_timezone}"
    
    free_slots = response.common_free_slots
    print(f"共 {len(free_slots)} 个空闲区间:")
    for i, slot in enumerate(free_slots):
        print(f"  区间{i+1}: {slot.start_time} ~ {slot.end_time} ({slot.duration_minutes}分钟)")
    
    assert len(free_slots) == 2, f"应该有2个空闲区间（两天各一个），但有 {len(free_slots)} 个"
    
    day1_slot = free_slots[0]
    assert_dt_equal(day1_slot.start_time, create_dt(2026, 4, 20, 9, 0), "第1天空闲区间开始时间")
    assert_dt_equal(day1_slot.end_time, create_dt(2026, 4, 20, 18, 0), "第1天空闲区间结束时间")
    assert day1_slot.duration_minutes == 540, f"第1天空闲区间应该是540分钟，但实际是 {day1_slot.duration_minutes} 分钟"
    
    day2_slot = free_slots[1]
    assert_dt_equal(day2_slot.start_time, create_dt(2026, 4, 21, 9, 0), "第2天空闲区间开始时间")
    assert_dt_equal(day2_slot.end_time, create_dt(2026, 4, 21, 18, 0), "第2天空闲区间结束时间")
    assert day2_slot.duration_minutes == 540, f"第2天空闲区间应该是540分钟，但实际是 {day2_slot.duration_minutes} 分钟"
    
    assert len(response.individual_conflicts) == 1, f"应该有1个参会者的冲突信息，但有 {len(response.individual_conflicts)} 个"
    assert len(response.individual_conflicts[0].conflicts) == 0, f"不应该有个人冲突"
    
    print("✓ 测试7通过: 跨天边界场景")


def test_complete_integration_strict():
    """测试8: 完整集成 - 严格版"""
    
    attendees = [
        Attendee(
            id="1",
            name="张三",
            timezone="Asia/Shanghai",
            events=[
                Event(
                    title="团队会议",
                    start_time=create_dt(2026, 4, 20, 10, 0),
                    end_time=create_dt(2026, 4, 20, 12, 0)
                ),
                Event(
                    title="客户沟通",
                    start_time=create_dt(2026, 4, 20, 11, 0),
                    end_time=create_dt(2026, 4, 20, 13, 0)
                )
            ]
        )
    ]
    
    request = ScheduleRequest(
        attendees=attendees,
        work_start_hour=9,
        work_end_hour=18,
        reference_timezone='Asia/Shanghai'
    )
    
    response = process_schedule_request(request)
    
    assert response.work_start_hour == 9, f"工作开始时间错误: {response.work_start_hour}"
    assert response.work_end_hour == 18, f"工作结束时间错误: {response.work_end_hour}"
    assert response.reference_timezone == 'Asia/Shanghai', f"参考时区错误: {response.reference_timezone}"
    
    assert len(response.individual_conflicts) == 1, f"应该有1个参会者的冲突信息，但有 {len(response.individual_conflicts)} 个"
    
    attendee_conflict = response.individual_conflicts[0]
    assert attendee_conflict.attendee_id == "1", f"参会者ID错误: {attendee_conflict.attendee_id}"
    assert attendee_conflict.attendee_name == "张三", f"参会者姓名错误: {attendee_conflict.attendee_name}"
    
    assert len(attendee_conflict.conflicts) == 1, f"应该有1个冲突，但有 {len(attendee_conflict.conflicts)} 个"
    
    conflict = attendee_conflict.conflicts[0]
    
    event_titles = {conflict.event1.title, conflict.event2.title}
    assert event_titles == {"团队会议", "客户沟通"}, f"冲突事件标题错误: {event_titles}"
    
    assert_dt_equal(conflict.overlap_start, create_dt(2026, 4, 20, 11, 0), "重叠开始时间")
    assert_dt_equal(conflict.overlap_end, create_dt(2026, 4, 20, 12, 0), "重叠结束时间")
    
    free_slots = response.common_free_slots
    print(f"共 {len(free_slots)} 个空闲区间:")
    for i, slot in enumerate(free_slots):
        print(f"  区间{i+1}: {slot.start_time} ~ {slot.end_time} ({slot.duration_minutes}分钟)")
    
    assert len(free_slots) == 2, f"应该有2个空闲区间，但有 {len(free_slots)} 个"
    
    slot1 = free_slots[0]
    assert_dt_equal(slot1.start_time, create_dt(2026, 4, 20, 9, 0), "第一个空闲区间开始时间")
    assert_dt_equal(slot1.end_time, create_dt(2026, 4, 20, 10, 0), "第一个空闲区间结束时间")
    assert slot1.duration_minutes == 60, f"第一个空闲区间应该是60分钟，但实际是 {slot1.duration_minutes} 分钟"
    
    slot2 = free_slots[1]
    assert_dt_equal(slot2.start_time, create_dt(2026, 4, 20, 13, 0), "第二个空闲区间开始时间")
    assert_dt_equal(slot2.end_time, create_dt(2026, 4, 20, 18, 0), "第二个空闲区间结束时间")
    assert slot2.duration_minutes == 300, f"第二个空闲区间应该是300分钟，但实际是 {slot2.duration_minutes} 分钟"
    
    print("✓ 测试8通过: 完整集成")


def test_both_people_busy_same_time_strict():
    """测试9: 两人同时开会场景 - 严格版
    
    场景：
    - 张三（上海）: 10:00-11:00 有会
    - 李四（纽约）: 22:00-23:00 有会（前一天）
    
    时区分析：
    - 上海 10:00 UTC+8 = UTC 02:00
    - 纽约 22:00 UTC-4 = UTC 02:00
    
    结论：两人在同一UTC时间都有空？不，都在开会！
    
    正确理解：
    - 张三（上海）10:00-11:00 开会 = UTC 02:00-03:00
    - 李四（纽约）前一天22:00-23:00 开会 = UTC 02:00-03:00
    
    所以两人在 UTC 02:00-03:00 都在开会！
    
    参考时区：上海
    - 工作时间：9:00-18:00 上海时间
    - 张三繁忙：10:00-11:00
    - 李四繁忙（纽约时间）：前一天22:00-23:00 = 上海时间当天10:00-11:00
    
    所以：
    - 10:00-11:00 两人都在开会 → 共同繁忙
    - 空闲区间应该是：9:00-10:00 和 11:00-18:00
    """
    
    shanghai_tz = pytz.timezone('Asia/Shanghai')
    ny_tz = pytz.timezone('America/New_York')
    
    print("\n" + "=" * 50)
    print("测试9: 两人同时开会场景")
    print("=" * 50)
    
    shanghai_10am = shanghai_tz.localize(datetime(2026, 4, 20, 10, 0))
    shanghai_11am = shanghai_tz.localize(datetime(2026, 4, 20, 11, 0))
    
    ny_10pm = ny_tz.localize(datetime(2026, 4, 19, 22, 0))
    ny_11pm = ny_tz.localize(datetime(2026, 4, 19, 23, 0))
    
    print(f"\n时区转换验证：")
    print(f"  上海 10:00 UTC+8 = UTC {shanghai_10am.astimezone(pytz.UTC)}")
    print(f"  上海 11:00 UTC+8 = UTC {shanghai_11am.astimezone(pytz.UTC)}")
    print(f"  纽约 22:00 UTC-4 (前一天) = UTC {ny_10pm.astimezone(pytz.UTC)}")
    print(f"  纽约 23:00 UTC-4 (前一天) = UTC {ny_11pm.astimezone(pytz.UTC)}")
    
    assert shanghai_10am.astimezone(pytz.UTC) == ny_10pm.astimezone(pytz.UTC), \
        f"上海10:00和纽约前一天22:00应该是同一个UTC时间"
    assert shanghai_11am.astimezone(pytz.UTC) == ny_11pm.astimezone(pytz.UTC), \
        f"上海11:00和纽约前一天23:00应该是同一个UTC时间"
    
    print(f"\n✓ 验证：两人会议时间完全相同 (UTC 02:00-03:00)")
    
    attendees = [
        Attendee(
            id="1",
            name="张三（上海）",
            timezone="Asia/Shanghai",
            events=[
                Event(
                    title="团队会议",
                    start_time=shanghai_10am,
                    end_time=shanghai_11am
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
                    start_time=ny_10pm,
                    end_time=ny_11pm
                )
            ]
        )
    ]
    
    request = ScheduleRequest(
        attendees=attendees,
        work_start_hour=9,
        work_end_hour=18,
        reference_timezone='Asia/Shanghai'
    )
    
    response = process_schedule_request(request)
    
    free_slots = response.common_free_slots
    
    print(f"\n检测到 {len(free_slots)} 个空闲区间:")
    for i, slot in enumerate(free_slots):
        print(f"  区间{i+1}: {slot.start_time} ~ {slot.end_time} ({slot.duration_minutes}分钟)")
    
    print(f"\n期望结果：")
    print(f"  - 共同繁忙时段: 10:00-11:00（两人都在开会）")
    print(f"  - 空闲区间1: 09:00-10:00 (60分钟)")
    print(f"  - 空闲区间2: 11:00-18:00 (420分钟)")
    
    assert len(free_slots) == 2, f"应该有2个空闲区间，但有 {len(free_slots)} 个"
    
    slot1 = free_slots[0]
    assert_dt_equal(slot1.start_time, create_dt(2026, 4, 20, 9, 0), "第一个空闲区间开始时间")
    assert_dt_equal(slot1.end_time, create_dt(2026, 4, 20, 10, 0), "第一个空闲区间结束时间")
    assert slot1.duration_minutes == 60, f"第一个空闲区间应该是60分钟，但实际是 {slot1.duration_minutes} 分钟"
    
    slot2 = free_slots[1]
    assert_dt_equal(slot2.start_time, create_dt(2026, 4, 20, 11, 0), "第二个空闲区间开始时间")
    assert_dt_equal(slot2.end_time, create_dt(2026, 4, 20, 18, 0), "第二个空闲区间结束时间")
    assert slot2.duration_minutes == 420, f"第二个空闲区间应该是420分钟，但实际是 {slot2.duration_minutes} 分钟"
    
    print("\n✓ 测试9通过: 两人同时开会场景")


def test_full_day_occupied_strict():
    """测试10: 全天被会议占满场景 - 严格版
    
    场景：
    - 工作时间：9:00-18:00
    - 会议1: 9:00-12:00
    - 会议2: 12:00-15:00
    - 会议3: 15:00-18:00
    
    结果：工作时间完全被占满，空闲区间应该是空列表 []
    """
    
    print("\n" + "=" * 50)
    print("测试10: 全天被会议占满场景")
    print("=" * 50)
    
    attendees = [
        Attendee(
            id="1",
            name="张三",
            timezone="Asia/Shanghai",
            events=[
                Event(
                    title="上午会议",
                    start_time=create_dt(2026, 4, 20, 9, 0),
                    end_time=create_dt(2026, 4, 20, 12, 0)
                ),
                Event(
                    title="下午会议1",
                    start_time=create_dt(2026, 4, 20, 12, 0),
                    end_time=create_dt(2026, 4, 20, 15, 0)
                ),
                Event(
                    title="下午会议2",
                    start_time=create_dt(2026, 4, 20, 15, 0),
                    end_time=create_dt(2026, 4, 20, 18, 0)
                )
            ]
        )
    ]
    
    request = ScheduleRequest(
        attendees=attendees,
        analysis_start=create_dt(2026, 4, 20, 0, 0),
        analysis_end=create_dt(2026, 4, 21, 0, 0),
        work_start_hour=9,
        work_end_hour=18,
        reference_timezone='Asia/Shanghai'
    )
    
    response = process_schedule_request(request)
    
    free_slots = response.common_free_slots
    
    print(f"\n会议安排：")
    print(f"  - 9:00-12:00 上午会议")
    print(f"  - 12:00-15:00 下午会议1")
    print(f"  - 15:00-18:00 下午会议2")
    print(f"  - 工作时间: 9:00-18:00")
    print(f"\n检测到 {len(free_slots)} 个空闲区间")
    
    assert len(free_slots) == 0, f"工作时间完全被占满，空闲区间应该是空列表，但有 {len(free_slots)} 个"
    
    print("\n✓ 验证：工作时间完全被占满，空闲区间是空列表 []")
    print("✓ 测试10通过: 全天被会议占满场景")


def test_dst_transition_march_strict():
    """测试11: 夏令时开始日测试（2026年3月8日）- 严格版
    
    美国夏令时：2026年3月8日 2:00 AM → 3:00 AM
    即：2:00-3:00 这一小时不存在
    
    场景：
    - 纽约时间 3月8日 1:30-3:30 有会
    - 转换到 UTC 后应该如何计算？
    
    注意：中国不使用夏令时，但美国使用。
    测试目的：确保代码在处理有夏令时切换的时区时不会出错。
    """
    
    print("\n" + "=" * 50)
    print("测试11: 夏令时开始日（2026年3月8日）")
    print("=" * 50)
    
    ny_tz = pytz.timezone('America/New_York')
    
    print(f"\n美国夏令时说明：")
    print(f"  - 2026年3月8日 2:00 AM → 3:00 AM")
    print(f"  - 即：2:00-3:00 这一小时不存在")
    print(f"  - 当天实际只有23小时")
    
    naive_dt_130 = datetime(2026, 3, 8, 1, 30)
    naive_dt_330 = datetime(2026, 3, 8, 3, 30)
    
    dt_130 = ny_tz.localize(naive_dt_130, is_dst=None)
    dt_330 = ny_tz.localize(naive_dt_330, is_dst=None)
    
    print(f"\n会议时间（纽约）：")
    print(f"  - 开始: {dt_130}")
    print(f"  - 结束: {dt_330}")
    
    dt_130_utc = dt_130.astimezone(pytz.UTC)
    dt_330_utc = dt_330.astimezone(pytz.UTC)
    
    print(f"\n转换为 UTC：")
    print(f"  - 开始: {dt_130_utc}")
    print(f"  - 结束: {dt_330_utc}")
    
    duration_hours = (dt_330_utc - dt_130_utc).total_seconds() / 3600
    print(f"\n会议实际时长：{duration_hours} 小时")
    print(f"  (因为夏令时切换，1:30-3:30 实际只有1小时)")
    
    attendees = [
        Attendee(
            id="1",
            name="李四（纽约）",
            timezone="America/New_York",
            events=[
                Event(
                    title="夏令时切换日会议",
                    start_time=dt_130,
                    end_time=dt_330
                )
            ]
        )
    ]
    
    request = ScheduleRequest(
        attendees=attendees,
        analysis_start=pytz.timezone('America/New_York').localize(datetime(2026, 3, 8, 0, 0)),
        analysis_end=pytz.timezone('America/New_York').localize(datetime(2026, 3, 9, 0, 0)),
        work_start_hour=9,
        work_end_hour=18,
        reference_timezone='America/New_York'
    )
    
    response = process_schedule_request(request)
    
    free_slots = response.common_free_slots
    
    print(f"\n检测到 {len(free_slots)} 个空闲区间")
    for i, slot in enumerate(free_slots):
        print(f"  区间{i+1}: {slot.start_time} ~ {slot.end_time} ({slot.duration_minutes}分钟)")
    
    print(f"\n验证：")
    print(f"  - 会议时间: 1:30-3:30 (非工作时间)")
    print(f"  - 工作时间: 9:00-18:00")
    print(f"  - 期望：工作时间内没有会议，应该有1个空闲区间 (9:00-18:00 = 540分钟)")
    
    assert len(free_slots) == 1, f"应该有1个空闲区间，但有 {len(free_slots)} 个"
    assert free_slots[0].duration_minutes == 540, f"空闲区间应该是540分钟，但实际是 {free_slots[0].duration_minutes} 分钟"
    
    print("\n✓ 测试11通过: 夏令时开始日（2026年3月8日）")


def test_dst_transition_november_strict():
    """测试12: 夏令时结束日测试（2026年11月1日）- 严格版
    
    美国夏令时：2026年11月1日 2:00 AM → 1:00 AM
    即：1:00-2:00 这一小时重复两次
    
    场景：
    - 纽约时间 11月1日 1:30-2:30 有会
    - 转换到 UTC 后应该如何计算？
    
    注意：中国不使用夏令时，但美国使用。
    测试目的：确保代码在处理有夏令时切换的时区时不会出错。
    """
    
    print("\n" + "=" * 50)
    print("测试12: 夏令时结束日（2026年11月1日）")
    print("=" * 50)
    
    ny_tz = pytz.timezone('America/New_York')
    
    print(f"\n美国夏令时说明：")
    print(f"  - 2026年11月1日 2:00 AM → 1:00 AM")
    print(f"  - 即：1:00-2:00 这一小时重复两次")
    print(f"  - 当天实际有25小时")
    
    naive_dt_130 = datetime(2026, 11, 1, 1, 30)
    naive_dt_230 = datetime(2026, 11, 1, 2, 30)
    
    dt_130 = ny_tz.localize(naive_dt_130, is_dst=True)
    dt_230 = ny_tz.localize(naive_dt_230, is_dst=False)
    
    print(f"\n会议时间（纽约）：")
    print(f"  - 开始: {dt_130} (DST=True)")
    print(f"  - 结束: {dt_230} (DST=False)")
    
    dt_130_utc = dt_130.astimezone(pytz.UTC)
    dt_230_utc = dt_230.astimezone(pytz.UTC)
    
    print(f"\n转换为 UTC：")
    print(f"  - 开始: {dt_130_utc}")
    print(f"  - 结束: {dt_230_utc}")
    
    duration_hours = (dt_230_utc - dt_130_utc).total_seconds() / 3600
    print(f"\n会议实际时长：{duration_hours} 小时")
    print(f"  (因为夏令时切换，1:30-2:30 实际有2小时)")
    
    attendees = [
        Attendee(
            id="1",
            name="李四（纽约）",
            timezone="America/New_York",
            events=[
                Event(
                    title="夏令时切换日会议",
                    start_time=dt_130,
                    end_time=dt_230
                )
            ]
        )
    ]
    
    request = ScheduleRequest(
        attendees=attendees,
        analysis_start=pytz.timezone('America/New_York').localize(datetime(2026, 11, 1, 0, 0)),
        analysis_end=pytz.timezone('America/New_York').localize(datetime(2026, 11, 2, 0, 0)),
        work_start_hour=9,
        work_end_hour=18,
        reference_timezone='America/New_York'
    )
    
    response = process_schedule_request(request)
    
    free_slots = response.common_free_slots
    
    print(f"\n检测到 {len(free_slots)} 个空闲区间")
    for i, slot in enumerate(free_slots):
        print(f"  区间{i+1}: {slot.start_time} ~ {slot.end_time} ({slot.duration_minutes}分钟)")
    
    print(f"\n验证：")
    print(f"  - 会议时间: 1:30-2:30 (非工作时间)")
    print(f"  - 工作时间: 9:00-18:00")
    print(f"  - 期望：工作时间内没有会议，应该有1个空闲区间 (9:00-18:00 = 540分钟)")
    
    assert len(free_slots) == 1, f"应该有1个空闲区间，但有 {len(free_slots)} 个"
    assert free_slots[0].duration_minutes == 540, f"空闲区间应该是540分钟，但实际是 {free_slots[0].duration_minutes} 分钟"
    
    print("\n✓ 测试12通过: 夏令时结束日（2026年11月1日）")


def main():
    print("\n" + "=" * 60)
    print("  严格测试 - 开始执行")
    print("=" * 60 + "\n")
    
    try:
        test_event_conflict_detection_strict()
        test_attendee_conflicts_strict()
        test_cross_day_events_strict()
        test_interval_merging_strict()
        test_free_slot_no_events_strict()
        test_free_slot_with_events_strict()
        test_cross_timezone_strict()
        test_cross_day_boundary_strict()
        test_complete_integration_strict()
        test_both_people_busy_same_time_strict()
        test_full_day_occupied_strict()
        test_dst_transition_march_strict()
        test_dst_transition_november_strict()
        
        print("\n" + "=" * 60)
        print("  ✓ 所有严格测试通过！")
        print("=" * 60 + "\n")
        
    except AssertionError as e:
        print(f"\n✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        raise
    except Exception as e:
        print(f"\n✗ 发生错误: {e}")
        import traceback
        traceback.print_exc()
        raise


if __name__ == "__main__":
    main()
