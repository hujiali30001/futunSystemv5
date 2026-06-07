"""
统计报表 API 端点 - 日订单报表、收益趋势、对冲订单列表。
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.models.user import User
from backend.models.rule import ArbitrageRule
from backend.models.order import HedgingOrder
from sqlalchemy import text
router = APIRouter()

@router.get("/reports/daily", tags=["报表"])
async def daily_report(db=Depends(get_db), user=Depends(get_current_user)):
    """日订单报表：今日利润、当月利润、累计利润、活跃规则数"""
    today = (await db.execute(text("SELECT COALESCE(SUM(profit),0) FROM hedging_orders WHERE user_id=:uid AND status='completed' AND executed_at>=CURRENT_DATE"),{'uid':user.id})).scalar() or 0
    month = (await db.execute(text("SELECT COALESCE(SUM(profit),0) FROM hedging_orders WHERE user_id=:uid AND status='completed' AND executed_at>=date_trunc('month',CURRENT_DATE)"),{'uid':user.id})).scalar() or 0
    total = (await db.execute(text("SELECT COALESCE(SUM(profit),0) FROM hedging_orders WHERE user_id=:uid AND status='completed'"),{'uid':user.id})).scalar() or 0
    active = (await db.execute(select(func.count()).select_from(ArbitrageRule).where(ArbitrageRule.user_id==user.id, ArbitrageRule.status.in_(['running','monitoring'])))).scalar() or 0
    return {"code":0,"data":{"today_profit":float(today),"month_profit":float(month),"total_profit":float(total),"active_rules":active}}

@router.get("/reports/hedging-orders", tags=["报表"])
async def hedging_orders(page:int=Query(1), page_size:int=Query(20), db=Depends(get_db), user=Depends(get_current_user)):
    """对冲订单列表（分页）"""
    q = select(HedgingOrder).where(HedgingOrder.user_id==user.id).order_by(HedgingOrder.created_at.desc())
    total = (await db.execute(select(func.count()).select_from(q.subquery()))).scalar()
    result = await db.execute(q.offset((page-1)*page_size).limit(page_size))
    return {"code":0,"data":[{"id":o.id,"rule_id":o.rule_id,"symbol":o.symbol,"order_type":o.order_type,"profit":float(o.profit),"status":o.status} for o in result.scalars().all()],"total":total,"page":page,"page_size":page_size}
