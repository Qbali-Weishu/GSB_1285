from datetime import datetime, timedelta, time, date
from typing import List, Optional, Tuple
import pytz

from app.models import (
    Event, Attendee, Conflict, AttendeeConflicts, 
    FreeSlot, ScheduleRequest, ScheduleResponse
)


def check_event_conflict(event1: Event, event2: Event) -> Optional[Tuple[datetime, datetime]]:
    start1 = event1.start_time
    end1 = event1.end_time
    start2 = event2.start_time
    end2 = event2.end_time
    
    overlap_start = max(start1, start2)
    overlap_end = min(end1, end2)
    
    if overlap_start < overlap_end:
        return (overlap_start, overlap_end)
    return None


def find_attendee_conflicts(attendee: Attendee) -> List[Conflict]:
    conflicts: List[Conflict] = []
    events = attendee.events
    
    if len(events) < 2:
        return conflicts
    
    scan_events: List[Tuple[datetime, int, Event]] = []
    for event in events:
        scan_events.append((event.start_time, 1, event))
        scan_events.append((event.end_time, 0, event))
    
    scan_events.sort(key=lambda x: (x[0], x[1]))
    
    active_events: List[Event] = []
    
    for scan_time, event_type, event in scan_events:
        if event_type == 1:
            for active in active_events:
                overlap = check_event_conflict(active, event)
                if overlap:
                    conflicts.append(Conflict(
                        event1=active,
                        event2=event,
                        overlap_start=overlap[0],
                        overlap_end=overlap[1]
                    ))
            active_events.append(event)
        else:
            if event in active_events:
                active_events.remove(event)
    
    return conflicts


def normalize_timezone(dt: datetime, target_tz: str = 'UTC') -> datetime:
    if dt.tzinfo is None:
        raise ValueError(f"Datetime {dt} must have timezone info")
    
    target_timezone = pytz.timezone(target_tz)
    return dt.astimezone(target_timezone)


def convert_event_to_timezone(event: Event, target_tz: str) -> Event:
    return Event(
        title=event.title,
        start_time=normalize_timezone(event.start_time, target_tz),
        end_time=normalize_timezone(event.end_time, target_tz)
    )


def split_cross_day_event(event: Event) -> List[Event]:
    start = event.start_time
    end = event.end_time
    
    if start.date() == end.date():
        return [event]
    
    split_events: List[Event] = []
    current_start = start
    
    while current_start.date() < end.date():
        next_day = current_start.date() + timedelta(days=1)
        day_end = datetime.combine(next_day, time.min, tzinfo=current_start.tzinfo)
        
        split_events.append(Event(
            title=f"{event.title} (Day {len(split_events) + 1})",
            start_time=current_start,
            end_time=day_end
        ))
        
        current_start = day_end
    
    if current_start < end:
        split_events.append(Event(
            title=f"{event.title} (Day {len(split_events) + 1})",
            start_time=current_start,
            end_time=end
        ))
    
    return split_events


def get_dates_in_range(start_date: date, end_date: date) -> List[date]:
    dates = []
    current = start_date
    while current < end_date:
        dates.append(current)
        current += timedelta(days=1)
    return dates


def get_analysis_date_range(
    request: ScheduleRequest,
    reference_tz: str
) -> Tuple[datetime, datetime]:
    ref_tz = pytz.timezone(reference_tz)
    
    all_events_ref_tz: List[Event] = []
    for attendee in request.attendees:
        for event in attendee.events:
            all_events_ref_tz.append(convert_event_to_timezone(event, reference_tz))
    
    if request.analysis_start and request.analysis_end:
        return (
            normalize_timezone(request.analysis_start, reference_tz),
            normalize_timezone(request.analysis_end, reference_tz)
        )
    
    if all_events_ref_tz:
        min_start = min(e.start_time for e in all_events_ref_tz)
        max_end = max(e.end_time for e in all_events_ref_tz)
        
        start_date = min_start.date()
        end_date = max_end.date() + timedelta(days=1)
        
        analysis_start = ref_tz.localize(datetime.combine(start_date, time.min))
        analysis_end = ref_tz.localize(datetime.combine(end_date, time.min))
        
        if request.analysis_start:
            analysis_start = normalize_timezone(request.analysis_start, reference_tz)
        if request.analysis_end:
            analysis_end = normalize_timezone(request.analysis_end, reference_tz)
        
        return (analysis_start, analysis_end)
    
    today = date.today()
    return (
        ref_tz.localize(datetime.combine(today, time.min)),
        ref_tz.localize(datetime.combine(today + timedelta(days=1), time.min))
    )


def get_all_busy_intervals(
    attendees: List[Attendee],
    target_tz: str,
    analysis_start: datetime,
    analysis_end: datetime
) -> List[Tuple[datetime, datetime]]:
    busy_intervals: List[Tuple[datetime, datetime]] = []
    
    for attendee in attendees:
        for event in attendee.events:
            event_converted = convert_event_to_timezone(event, target_tz)
            
            split_events = split_cross_day_event(event_converted)
            
            for split_event in split_events:
                actual_start = max(split_event.start_time, analysis_start)
                actual_end = min(split_event.end_time, analysis_end)
                
                if actual_start < actual_end:
                    busy_intervals.append((actual_start, actual_end))
    
    return busy_intervals


def merge_overlapping_intervals(
    intervals: List[Tuple[datetime, datetime]]
) -> List[Tuple[datetime, datetime]]:
    if not intervals:
        return []
    
    sorted_intervals = sorted(intervals, key=lambda x: x[0])
    merged = [sorted_intervals[0]]
    
    for current in sorted_intervals[1:]:
        last = merged[-1]
        
        if current[0] <= last[1]:
            merged[-1] = (last[0], max(last[1], current[1]))
        else:
            merged.append(current)
    
    return merged


def calculate_common_free_slots(
    merged_busy: List[Tuple[datetime, datetime]],
    analysis_start: datetime,
    analysis_end: datetime,
    work_start_hour: int,
    work_end_hour: int,
    reference_tz: str
) -> List[FreeSlot]:
    free_slots: List[FreeSlot] = []
    
    ref_tz = pytz.timezone(reference_tz)
    
    analysis_start_ref = normalize_timezone(analysis_start, reference_tz)
    analysis_end_ref = normalize_timezone(analysis_end, reference_tz)
    
    start_date = analysis_start_ref.date()
    end_date = analysis_end_ref.date()
    
    dates = get_dates_in_range(start_date, end_date)
    
    merged_busy_ref = [
        (normalize_timezone(start, reference_tz), normalize_timezone(end, reference_tz))
        for start, end in merged_busy
    ]
    
    for current_date in dates:
        work_start_ref = ref_tz.localize(
            datetime.combine(current_date, time(hour=work_start_hour))
        )
        work_end_ref = ref_tz.localize(
            datetime.combine(current_date, time(hour=work_end_hour))
        )
        
        work_start_actual = max(work_start_ref, analysis_start_ref)
        work_end_actual = min(work_end_ref, analysis_end_ref)
        
        if work_start_actual >= work_end_actual:
            continue
        
        day_busy: List[Tuple[datetime, datetime]] = []
        for busy_start, busy_end in merged_busy_ref:
            overlap_start = max(busy_start, work_start_actual)
            overlap_end = min(busy_end, work_end_actual)
            
            if overlap_start < overlap_end:
                day_busy.append((overlap_start, overlap_end))
        
        day_busy = merge_overlapping_intervals(day_busy)
        
        current_time = work_start_actual
        for busy_start, busy_end in day_busy:
            if current_time < busy_start:
                duration = int((busy_start - current_time).total_seconds() / 60)
                free_slots.append(FreeSlot(
                    start_time=current_time,
                    end_time=busy_start,
                    duration_minutes=duration
                ))
            current_time = max(current_time, busy_end)
        
        if current_time < work_end_actual:
            duration = int((work_end_actual - current_time).total_seconds() / 60)
            free_slots.append(FreeSlot(
                start_time=current_time,
                end_time=work_end_actual,
                duration_minutes=duration
            ))
    
    return free_slots


def process_schedule_request(request: ScheduleRequest) -> ScheduleResponse:
    reference_tz = request.reference_timezone
    
    analysis_start, analysis_end = get_analysis_date_range(request, reference_tz)
    
    individual_conflicts: List[AttendeeConflicts] = []
    for attendee in request.attendees:
        conflicts = find_attendee_conflicts(attendee)
        individual_conflicts.append(AttendeeConflicts(
            attendee_id=attendee.id,
            attendee_name=attendee.name,
            conflicts=conflicts
        ))
    
    busy_intervals = get_all_busy_intervals(
        request.attendees, 
        reference_tz,
        analysis_start,
        analysis_end
    )
    
    merged_busy = merge_overlapping_intervals(busy_intervals)
    
    common_free_slots = calculate_common_free_slots(
        merged_busy,
        analysis_start,
        analysis_end,
        request.work_start_hour,
        request.work_end_hour,
        reference_tz
    )
    
    return ScheduleResponse(
        individual_conflicts=individual_conflicts,
        common_free_slots=common_free_slots,
        work_start_hour=request.work_start_hour,
        work_end_hour=request.work_end_hour,
        reference_timezone=reference_tz,
        analysis_start=analysis_start,
        analysis_end=analysis_end
    )
