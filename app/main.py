from fastapi import FastAPI, HTTPException
from app.models import ScheduleRequest, ScheduleResponse
from app.services import process_schedule_request

app = FastAPI(
    title="日程安排分析 API",
    description="分析参会者日程安排，检测时间冲突并计算共同空闲区间",
    version="1.0.0"
)


@app.post("/api/schedule/analyze", response_model=ScheduleResponse)
async def analyze_schedule(request: ScheduleRequest) -> ScheduleResponse:
    """
    分析参会者的日程安排
    
    - 检测每个参会者的个人时间冲突
    - 计算所有参会者在工作时段内的共同空闲区间
    - 正确处理跨天会议和跨时区问题
    
    Args:
        request: 包含参会者列表及其日程安排的请求对象
        
    Returns:
        包含个人冲突列表和共同空闲区间的响应对象
    """
    try:
        if not request.attendees:
            raise HTTPException(
                status_code=400,
                detail="参会者列表不能为空"
            )
        
        for attendee in request.attendees:
            for event in attendee.events:
                if event.start_time.tzinfo is None:
                    raise HTTPException(
                        status_code=400,
                        detail=f"参会者 {attendee.name} 的会议 '{event.title}' 开始时间必须带有时区信息"
                    )
                if event.end_time.tzinfo is None:
                    raise HTTPException(
                        status_code=400,
                        detail=f"参会者 {attendee.name} 的会议 '{event.title}' 结束时间必须带有时区信息"
                    )
                if event.start_time >= event.end_time:
                    raise HTTPException(
                        status_code=400,
                        detail=f"参会者 {attendee.name} 的会议 '{event.title}' 开始时间必须早于结束时间"
                    )
        
        if request.analysis_start is not None and request.analysis_start.tzinfo is None:
            raise HTTPException(
                status_code=400,
                detail="分析起始时间必须带有时区信息"
            )
        if request.analysis_end is not None and request.analysis_end.tzinfo is None:
            raise HTTPException(
                status_code=400,
                detail="分析结束时间必须带有时区信息"
            )
        
        if request.work_start_hour < 0 or request.work_start_hour >= 24:
            raise HTTPException(
                status_code=400,
                detail="工作开始时间必须在 0-23 之间"
            )
        
        if request.work_end_hour <= 0 or request.work_end_hour > 24:
            raise HTTPException(
                status_code=400,
                detail="工作结束时间必须在 1-24 之间"
            )
        
        if request.work_start_hour >= request.work_end_hour:
            raise HTTPException(
                status_code=400,
                detail="工作开始时间必须早于工作结束时间"
            )
        
        return process_schedule_request(request)
        
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"服务器内部错误: {str(e)}"
        )


@app.get("/")
async def root():
    return {
        "message": "日程安排分析 API 服务",
        "docs": "/docs",
        "openapi": "/openapi.json"
    }
