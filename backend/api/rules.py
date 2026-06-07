"""
套利规则 API 端点 - 规则 CRUD、状态操作（启动/停止/挂起/关闭/调仓/初始化）。
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.models.user import User
from backend.models.rule import ArbitrageRule
router = APIRouter()

class RuleCreate(BaseModel):
    name: str = ""; mode: str = "live"; long_exchange: str = ""; short_exchange: str = ""
    long_trade_type: str = "linear"; short_trade_type: str = "linear"
    long_symbol: str = ""; short_symbol: str = ""; long_leverage: int = 1; short_leverage: int = 1
    hedge_total_amount: float = 0; hedge_spread_pct: float = 0; clear_spread_pct: float = 0
    min_hedge_amount: float = 0; max_hedge_amount: float = 0; max_slippage_pct: float = 0.1

class RuleResponse(BaseModel):
    id: int; name: str; status: str; mode: str; long_exchange: str; short_exchange: str
    long_symbol: str; short_symbol: str; hedge_total_amount: float; hedge_spread_pct: float
    clear_spread_pct: float; total_profit: float; total_trades: int
    class Config: from_attributes = True

@router.get("/rules", tags=["规则"])
async def list_rules(page:int=Query(1), page_size:int=Query(20), status:str=Query(""), db=Depends(get_db), user=Depends(get_current_user)):
    query = select(ArbitrageRule).where(ArbitrageRule.user_id==user.id)
    if status: query = query.where(ArbitrageRule.status==status)
    query = query.order_by(ArbitrageRule.updated_at.desc())
    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar()
    result = await db.execute(query.offset((page-1)*page_size).limit(page_size))
    return {"code":0,"data":[RuleResponse.model_validate(r).model_dump() for r in result.scalars().all()],"total":total,"page":page,"page_size":page_size}

@router.post("/rules", tags=["规则"])
async def create_rule(req:RuleCreate, db=Depends(get_db), user=Depends(get_current_user)):
    rule = ArbitrageRule(user_id=user.id, name=req.name or f"{req.long_symbol}/{req.short_symbol}", mode=req.mode, long_exchange=req.long_exchange, short_exchange=req.short_exchange, long_trade_type=req.long_trade_type, short_trade_type=req.short_trade_type, long_symbol=req.long_symbol, short_symbol=req.short_symbol, long_leverage=req.long_leverage, short_leverage=req.short_leverage, hedge_total_amount=req.hedge_total_amount, hedge_spread_pct=req.hedge_spread_pct, clear_spread_pct=req.clear_spread_pct, min_hedge_amount=req.min_hedge_amount, max_hedge_amount=req.max_hedge_amount, max_slippage_pct=req.max_slippage_pct)
    db.add(rule); await db.commit(); await db.refresh(rule)
    return {"code":0,"msg":"规则创建成功","data":{"id":rule.id}}

@router.get("/rules/{rule_id}", tags=["规则"])
async def get_rule(rule_id:int, db=Depends(get_db), user=Depends(get_current_user)):
    result = await db.execute(select(ArbitrageRule).where(ArbitrageRule.id==rule_id, ArbitrageRule.user_id==user.id))
    if not (rule:=result.scalar_one_or_none()): raise HTTPException(404,"规则不存在")
    return {"code":0,"data":RuleResponse.model_validate(rule).model_dump()}

@router.post("/rules/{rule_id}/start", tags=["规则"])
async def start_rule(rule_id:int, db=Depends(get_db), user=Depends(get_current_user)):
    rule = await _get_rule(rule_id, user.id, db); rule.status="running"; await db.commit()
    return {"code":0,"msg":"规则已启动"}

@router.post("/rules/{rule_id}/stop", tags=["规则"])
async def stop_rule(rule_id:int, db=Depends(get_db), user=Depends(get_current_user)):
    rule = await _get_rule(rule_id, user.id, db); rule.status="stopped"; await db.commit()
    return {"code":0,"msg":"规则已停止"}

@router.post("/rules/{rule_id}/suspend", tags=["规则"])
async def suspend_rule(rule_id:int, db=Depends(get_db), user=Depends(get_current_user)):
    rule = await _get_rule(rule_id, user.id, db); rule.status="suspended"; await db.commit()
    return {"code":0,"msg":"规则已挂起"}

@router.post("/rules/{rule_id}/close", tags=["规则"])
async def close_rule(rule_id:int, db=Depends(get_db), user=Depends(get_current_user)):
    rule = await _get_rule(rule_id, user.id, db); rule.status="closed"; await db.commit()
    return {"code":0,"msg":"规则已关闭"}

@router.post("/rules/{rule_id}/clone", tags=["规则"])
async def clone_rule(rule_id:int, db=Depends(get_db), user=Depends(get_current_user)):
    rule = await _get_rule(rule_id, user.id, db)
    new_rule = ArbitrageRule(user_id=user.id)
    for col in ArbitrageRule.__table__.columns:
        if col.name not in ('id','created_at','updated_at','started_at','stopped_at'):
            setattr(new_rule, col.name, getattr(rule, col.name))
    new_rule.name = rule.name + " (副本)"; new_rule.status = "monitoring"
    db.add(new_rule); await db.commit(); await db.refresh(new_rule)
    return {"code":0,"msg":"规则已复制","data":{"id":new_rule.id}}

async def _get_rule(rule_id:int, user_id:int, db:AsyncSession) -> ArbitrageRule:
    result = await db.execute(select(ArbitrageRule).where(ArbitrageRule.id==rule_id, ArbitrageRule.user_id==user_id))
    if not (rule:=result.scalar_one_or_none()): raise HTTPException(404,"规则不存在")
    return rule
