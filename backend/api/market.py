"""
行情监控 API 端点 - 实时行情数据查询、差价曲线和历史资金费率接口。
"""
from fastapi import APIRouter, Depends, Query
from backend.core.deps import get_current_user
router = APIRouter()

@router.get("/snapshots", tags=["行情"])
async def market_snapshots(page: int=Query(1), page_size: int=Query(20), _=Depends(get_current_user)):
    """获取行情快照列表（分页 + 筛选）"""
    return {"code":0,"data":[],"total":0,"page":page,"page_size":page_size}

@router.get("/spread-chart", tags=["行情"])
async def spread_chart(symbol: str=Query(...), _=Depends(get_current_user)):
    """获取差价曲线数据（供 ECharts 图表使用）"""
    return {"code":0,"data":[]}

@router.get("/symbols", tags=["行情"])
async def available_symbols(_=Depends(get_current_user)):
    """获取交易所的可交易对列表"""
    return {"code":0,"data":[]}

@router.get("/funding-calendar", tags=["行情"])
async def funding_calendar(_=Depends(get_current_user)):
    """获取资金费率结算日历"""
    return {"code":0,"data":[]}

@router.get("/contract-health", tags=["行情"])
async def contract_health(_=Depends(get_current_user)):
    """获取合约健康状态（检测下架/暂停）"""
    return {"code":0,"data":[]}
