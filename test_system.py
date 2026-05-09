#!/usr/bin/env python3
"""
StarLing-Agent系统测试脚本
验证各组件是否正常工作
"""

import asyncio
import logging
import sys
import os

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.agent.core_agent import UniversalAgent
from core.evolution.evolution_engine import EvolutionEngine
from interfaces.mcp.mcp_client import MCPClient


def setup_logging():
    """设置日志"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )


async def test_agent():
    """测试核心智能体"""
    print("\n=== 测试核心智能体 ===")

    # 配置
    config = {
        'max_concurrent_tasks': 5,
        'timeout': 30,
        'tools': {
            'mcp': {
                'enabled': False  # 暂时禁用MCP进行本地测试
            }
        }
    }

    # 创建智能体
    agent = UniversalAgent(config)

    # 测试查询
    response = await agent.process_query(
        query="什么是人工智能？",
        user_id="test_user"
    )

    print(f"响应: {response.response}")
    print(f"置信度: {response.confidence}")
    print(f"处理时间: {response.processing_time:.2f}秒")
    print(f"执行步骤数: {len(response.steps)}")


async def test_evolution():
    """测试进化系统"""
    print("\n=== 测试进化系统 ===")

    # 配置
    config = {
        'evolution_interval': 60,  # 1分钟（测试用）
        'min_fitness_improvement': 0.01,
        'max_stagnation_generations': 5,
        'auto_evolve': True
    }

    # 创建进化引擎
    engine = EvolutionEngine(config)

    # 添加一些反馈
    await engine.add_feedback(
        session_id="test_session_1",
        user_id="test_user_1",
        query="什么是Python？",
        response="Python是一种编程语言",
        rating=4.0,
        category="accuracy",
        comment="回答准确"
    )

    await engine.add_feedback(
        session_id="test_session_2",
        user_id="test_user_2",
        query="如何学习机器学习？",
        response="机器学习需要数学基础",
        rating=3.0,
        category="relevance",
        comment="可以更详细一些"
    )

    # 获取进化仪表板
    dashboard = engine.get_evolution_dashboard()
    print(f"当前代数: {dashboard['current_generation']}")
    print(f"当前适应度: {dashboard['evolution_trend']['current_fitness']:.2f}")
    print(f"改进趋势: {dashboard['evolution_trend']['improvement']:.2f}")


async def test_mcp():
    """测试MCP集成"""
    print("\n=== 测试MCP集成 ===")

    # 配置
    config = {
        'enabled': False,  # 暂时禁用
        'server_url': 'http://localhost:8080',
        'ws_url': 'ws://localhost:8080'
    }

    # 创建MCP客户端
    client = MCPClient(config)

    if not config['enabled']:
        print("MCP已禁用，跳过测试")
        return

    try:
        await client.initialize()
        tools = await client.list_tools()
        print(f"可用工具数量: {len(tools)}")

        await client.close()
    except Exception as e:
        print(f"MCP测试失败: {str(e)}")


async def test_strategies():
    """测试策略模块"""
    print("\n=== 测试策略模块 ===")

    from strategies.tech.tech_strategy_expert import TechStrategyExpert
    from strategies.marketing.marketing_strategy_expert import MarketingStrategyExpert

    # 测试技术策略
    tech_config = {}
    tech_expert = TechStrategyExpert(tech_config)

    # 测试技术需求分析
    requirements = {
        'project_type': 'web',
        'scale': 'medium',
        'features': 25,
        'integrations': 3,
        'performance': {'response_time': 0.5},
        'security_level': 'basic'
    }

    analysis = tech_expert.analyze_requirements(requirements)
    print(f"项目复杂度: {analysis.complexity}")
    print(f"预估工作量: {analysis.estimated_effort}天")
    print(f"风险评估: {len(analysis.risks)}个风险")

    # 测试营销策略
    marketing_config = {}
    marketing_expert = MarketingStrategyExpert(marketing_config)

    # 测试市场分析
    market_analysis = marketing_expert.analyze_market('tech', {'geographic': 'china'})
    print(f"市场规模: {market_analysis.market_size['tam']}元")
    print(f"竞争对手数量: {len(market_analysis.competitors)}")
    print(f"机会数量: {len(market_analysis.opportunities)}")


async def main():
    """主函数"""
    setup_logging()
    print("开始测试StarLing-Agent系统...")

    try:
        # 测试各组件
        await test_agent()
        await test_evolution()
        await test_mcp()
        await test_strategies()

        print("\n✅ 所有测试完成！")

    except Exception as e:
        print(f"\n❌ 测试失败: {str(e)}")
        logging.exception("详细错误信息")


if __name__ == "__main__":
    asyncio.run(main())