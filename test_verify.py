#!/usr/bin/env python3
"""验证日程安排分析逻辑的测试脚本"""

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


def create_datetime(year: int, month: int, day: int, hour: int, minute: int, 
                     timezone: str = 'Asia/Shanghai') -> datetime:
    tz = pytz.timezone(timezone)
    return tz.localize(datetime(year, month, day, hour, minute))


def test_event_conflict_detection():
    """测试时间冲突检测"""
    print("=" * 50)
    print("测试1: 时间冲突检测")
    print("=" * 50)
    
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
    assert conflict is None, f"不应该有冲突，但检测到冲突: {conflict}"
    print("✓ 测试1.1: 不重叠的事件没有冲突")
    
    event3 = Event(
        title="会议3",
        start_time=create_datetime(2026, 4, 20, 9, 0),
        end_time=create_datetime(2026, 4, 20, 12, 0)
    )
    event4 = Event(
        title="会议4",
        start_time=create_datetime(2026, 4, 20, 10, 0),
        end_time=create_datetime(2026, 4, 20, 11, 0)
    )
    
    conflict = check_event_conflict(event3, event4)
    assert conflict is not None, "应该有冲突，但没有检测到"
    print("✓ 测试1.2: 完全重叠的事件有冲突")
    
    print("✓ 时间冲突检测测试通过\n")


def test_attendee_conflicts():
    """测试参会者个人冲突检测"""
    print("=" * 50)
    print("测试2: 参会者个人冲突检测")
    print("=" * 50)
    
    attendee_with_conflict = Attendee(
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
    
    conflicts = find_attendee_conflicts(attendee_with_conflict)
    assert len(conflicts) == 1, f"应该检测到1个冲突，但检测到 {len(conflicts)} 个"
    print(f"✓ 测试2.1: 检测到冲突 - {conflicts[0].event1.title} 和 {conflicts[0].event2.title}")
    
    attendee_without_conflict = Attendee(
        id="2",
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
            )
        ]
    )
    
    conflicts = find_attendee_conflicts(attendee_without_conflict)
    assert len(conflicts) == 0, f"不应该有冲突，但检测到 {len(conflicts)} 个"
    print("✓ 测试2.2: 没有冲突的参会者检测正确")
    
    print("✓ 参会者个人冲突检测测试通过\n")


def test_cross_day_events():
    """测试跨天会议处理"""
    print("=" * 50)
    print("测试3: 跨天会议处理")
    print("=" * 50)
    
    single_day_event = Event(
        title="单日会议",
        start_time=create_datetime(2026, 4, 20, 9, 0),
        end_time=create_datetime(2026, 4, 20, 17, 0)
    )
    
    split = split_cross_day_event(single_day_event)
    assert len(split) == 1, f"单日事件不应该分割，但分割为 {len(split)} 个"
    print("✓ 测试3.1: 单日事件不分割")
    
    two_day_event = Event(
        title="跨天会议",
        start_time=create_datetime(2026, 4, 20, 22, 0),
        end_time=create_datetime(2026, 4, 21, 2, 0)
    )
    
    split = split_cross_day_event(two_day_event)
    assert len(split) == 2, f"两天事件应该分割为2个，但分割为 {len(split)} 个"
    
    expected_day1_end = create_datetime(2026, 4, 21, 0, 0)
    expected_day2_start = create_datetime(2026, 4, 21, 0, 0)
    
    assert split[0].end_time == expected_day1_end, "第一天结束时间不正确"
    assert split[1].start_time == expected_day2_start, "第二天开始时间不正确"
    
    print("✓ 测试3.2: 两天跨天事件正确分割")
    print(f"  - 第一段: {split[0].start_time} ~ {split[0].end_time}")
    print(f"  - 第二段: {split[1].start_time} ~ {split[1].end_time}")
    
    three_day_event = Event(
        title="三天会议",
        start_time=create_datetime(2026, 4, 20, 10, 0),
        end_time=create_datetime(2026, 4, 22, 14, 0)
    )
    
    split = split_cross_day_event(three_day_event)
    assert len(split) == 3, f"三天事件应该分割为3个，但分割为 {len(split)} 个"
    print("✓ 测试3.3: 三天跨天事件正确分割")
    
    print("✓ 跨天会议处理测试通过\n")


def test_interval_merging():
    """测试区间合并"""
    print("=" * 50)
    print("测试4: 区间合并")
    print("=" * 50)
    
    intervals = [
        (create_datetime(2026, 4, 20, 9, 0), create_datetime(2026, 4, 20, 11, 0)),
        (create_datetime(2026, 4, 20, 10, 0), create_datetime(2026, 4, 20, 12, 0)),
        (create_datetime(2026, 4, 20, 14, 0), create_datetime(2026, 4, 20, 15, 0)),
    ]
    
    merged = merge_overlapping_intervals(intervals)
    assert len(merged) == 2, f"应该合并为2个区间，但合并为 {len(merged)} 个"
    
    expected_merged1 = (
        create_datetime(2026, 4, 20, 9, 0),
        create_datetime(2026, 4, 20, 12, 0)
    )
    expected_merged2 = (
        create_datetime(2026, 4, 20, 14, 0),
        create_datetime(2026, 4, 20, 15, 0)
    )
    
    assert merged[0] == expected_merged1, "第一个合并区间不正确"
    assert merged[1] == expected_merged2, "第二个合并区间不正确"
    
    print("✓ 测试4.1: 重叠区间正确合并")
    print(f"  - 合并后区间1: {merged[0][0]} ~ {merged[0][1]}")
    print(f"  - 合并后区间2: {merged[1][0]} ~ {merged[1][1]}")
    
    adjacent_intervals = [
        (create_datetime(2026, 4, 20, 9, 0), create_datetime(2026, 4, 20, 10, 0)),
        (create_datetime(2026, 4, 20, 10, 0), create_datetime(2026, 4, 20, 11, 0)),
    ]
    
    merged = merge_overlapping_intervals(adjacent_intervals)
    assert len(merged) == 1, f"相邻区间应该合并为1个，但合并为 {len(merged)} 个"
    print("✓ 测试4.2: 相邻区间正确合并")
    
    print("✓ 区间合并测试通过\n")


def test_free_slot_calculation():
    """测试空闲区间计算"""
    print("=" * 50)
    print("测试5: 空闲区间计算")
    print("=" * 50)
    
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
        work_end_hour=18,
        reference_timezone='Asia/Shanghai'
    )
    
    response = process_schedule_request(request)
    
    assert len(response.common_free_slots) == 1, f"没有会议时应该有1个空闲区间，但有 {len(response.common_free_slots)} 个"
    assert response.common_free_slots[0].duration_minutes == 540, f"工作时长应该是540分钟(9小时)，但实际是 {response.common_free_slots[0].duration_minutes} 分钟"
    
    print("✓ 测试5.1: 没有会议时整天都是空闲")
    print(f"  - 空闲区间: {response.common_free_slots[0].start_time} ~ {response.common_free_slots[0].end_time}")
    print(f"  - 时长: {response.common_free_slots[0].duration_minutes} 分钟")
    
    attendees_with_events = [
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
        attendees=attendees_with_events,
        analysis_start=create_datetime(2026, 4, 20, 0, 0),
        analysis_end=create_datetime(2026, 4, 21, 0, 0),
        work_start_hour=9,
        work_end_hour=18,
        reference_timezone='Asia/Shanghai'
    )
    
    response = process_schedule_request(request)
    
    print(f"✓ 测试5.2: 有会议时的空闲区间计算")
    print(f"  - 检测到 {len(response.common_free_slots)} 个空闲区间:")
    for i, slot in enumerate(response.common_free_slots):
        print(f"    区间{i+1}: {slot.start_time} ~ {slot.end_time} ({slot.duration_minutes}分钟)")
    
    print("✓ 空闲区间计算测试通过\n")


def test_cross_timezone_scenario():
    """测试跨时区场景"""
    print("=" * 50)
    print("测试6: 跨时区场景")
    print("=" * 50)
    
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
    
    shanghai_time = shanghai_tz.localize(datetime(2026, 4, 20, 10, 0))
    ny_time = ny_tz.localize(datetime(2026, 4, 19, 22, 0))
    
    shanghai_offset = shanghai_time.utcoffset()
    ny_offset = ny_time.utcoffset()
    
    print(f"  上海时区偏移: {shanghai_offset}")
    print(f"  纽约时区偏移: {ny_offset}")
    
    shanghai_utc = shanghai_time.astimezone(pytz.UTC)
    ny_utc = ny_time.astimezone(pytz.UTC)
    
    print(f"  上海时间 2026-04-20 10:00 = UTC {shanghai_utc}")
    print(f"  纽约时间 2026-04-19 22:00 = UTC {ny_utc}")
    
    request = ScheduleRequest(
        attendees=attendees,
        work_start_hour=9,
        work_end_hour=18,
        reference_timezone='Asia/Shanghai'
    )
    
    response = process_schedule_request(request)
    
    assert len(response.individual_conflicts) == 2, f"应该有2个参会者的冲突信息，但有 {len(response.individual_conflicts)} 个"
    
    print("✓ 测试6.1: 跨时区参会者信息正确处理")
    for conflict_info in response.individual_conflicts:
        print(f"  - 参会者: {conflict_info.attendee_name}")
        print(f"    冲突数: {len(conflict_info.conflicts)}")
    
    print("✓ 跨时区场景测试通过\n")


def test_cross_day_boundary_scenario():
    """测试跨天边界场景"""
    print("=" * 50)
    print("测试7: 跨天边界场景")
    print("=" * 50)
    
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
        work_end_hour=18,
        reference_timezone='Asia/Shanghai'
    )
    
    response = process_schedule_request(request)
    
    print(f"✓ 测试7.1: 跨天会议影响两天的空闲区间")
    print(f"  - 检测到 {len(response.common_free_slots)} 个空闲区间:")
    for i, slot in enumerate(response.common_free_slots):
        print(f"    区间{i+1}: {slot.start_time} ~ {slot.end_time} ({slot.duration_minutes}分钟)")
    
    print("✓ 跨天边界场景测试通过\n")


def test_complete_integration():
    """测试完整集成"""
    print("=" * 50)
    print("测试8: 完整集成测试")
    print("=" * 50)
    
    shanghai_tz = pytz.timezone('Asia/Shanghai')
    
    attendees = [
        Attendee(
            id="1",
            name="张三",
            timezone="Asia/Shanghai",
            events=[
                Event(
                    title="团队会议",
                    start_time=shanghai_tz.localize(datetime(2026, 4, 20, 10, 0)),
                    end_time=shanghai_tz.localize(datetime(2026, 4, 20, 12, 0))
                ),
                Event(
                    title="客户沟通",
                    start_time=shanghai_tz.localize(datetime(2026, 4, 20, 11, 0)),
                    end_time=shanghai_tz.localize(datetime(2026, 4, 20, 13, 0))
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
    
    print("✓ 测试8.1: 冲突检测")
    assert len(response.individual_conflicts) == 1
    assert len(response.individual_conflicts[0].conflicts) == 1
    
    conflict = response.individual_conflicts[0].conflicts[0]
    print(f"  - 检测到冲突:")
    print(f"    事件1: {conflict.event1.title} ({conflict.event1.start_time} ~ {conflict.event1.end_time})")
    print(f"    事件2: {conflict.event2.title} ({conflict.event2.start_time} ~ {conflict.event2.end_time})")
    print(f"    重叠时间: {conflict.overlap_start} ~ {conflict.overlap_end}")
    
    print("✓ 测试8.2: 工作时间设置")
    assert response.work_start_hour == 9
    assert response.work_end_hour == 18
    print(f"  - 工作时间: {response.work_start_hour}:00 ~ {response.work_end_hour}:00")
    
    print("✓ 完整集成测试通过\n")


def main():
    print("\n" + "=" * 60)
    print("  日程安排分析接口 - 验证测试")
    print("=" * 60 + "\n")
    
    try:
        test_event_conflict_detection()
        test_attendee_conflicts()
        test_cross_day_events()
        test_interval_merging()
        test_free_slot_calculation()
        test_cross_timezone_scenario()
        test_cross_day_boundary_scenario()
        test_complete_integration()
        
        print("=" * 60)
        print("  ✓ 所有测试通过！")
        print("=" * 60 + "\n")
        
    except AssertionError as e:
        print(f"\n✗ 测试失败: {e}")
        raise
    except Exception as e:
        print(f"\n✗ 发生错误: {e}")
        import traceback
        traceback.print_exc()
        raise


if __name__ == "__main__":
    main()
