"""
Web Search MCP Server 客户端示例 - 博查AI版本
展示如何连接和使用带有 token 鉴权的 streamable HTTP MCP server
"""

import asyncio
import os
import json
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def main():
    # 从环境变量获取配置
    server_url = os.getenv("MCP_SERVER_URL", "http://localhost:8000/mcp")
    api_token = os.getenv("MCP_API_TOKEN", "your-secret-token-here")

    print(f"连接到 MCP 服务器: {server_url}")
    print(f"使用 API Token: {api_token[:10]}...")

    try:
        # 连接到 streamable HTTP server
        async with streamablehttp_client(
            server_url,
            headers={"Authorization": f"Bearer {api_token}"}
        ) as (read_stream, write_stream, _):
            # 创建会话
            async with ClientSession(read_stream, write_stream) as session:
                # 初始化连接
                await session.initialize()
                print("✅ 已连接到 MCP 服务器")

                # 列出可用工具
                tools = await session.list_tools()
                print(f"\n📋 可用工具 ({len(tools.tools)} 个):")
                for tool in tools.tools:
                    print(f"  - {tool.name}: {tool.description}")

                # 获取搜索信息
                print("\n🔍 获取博查AI搜索信息...")
                info_result = await session.call_tool("get_search_info", {})
                if hasattr(info_result, 'content'):
                    info_data = json.loads(info_result.content[0].text)
                    print(f"搜索提供商: {info_data['search_provider']['name']}")
                    print(f"API端点: {info_data['search_provider']['api_endpoint']}")

                # 执行基本搜索
                print("\n🔍 执行基本网络搜索...")
                search_result = await session.call_tool(
                    "web_search",
                    {
                        "query": "Python编程教程",
                        "count": 3,
                        "summary": False
                    }
                )

                if hasattr(search_result, 'content'):
                    result_data = json.loads(search_result.content[0].text)
                    print(f"搜索结果总数: {result_data.get('total_results', 0)}")

                    if result_data.get('web_pages'):
                        print(f"\n网页结果 ({len(result_data['web_pages'])} 条):")
                        for i, page in enumerate(result_data['web_pages'][:3], 1):
                            print(f"{i}. {page['name']}")
                            print(f"   URL: {page['url']}")
                            print(f"   摘要: {page['snippet'][:100]}...")
                            print()

                # 高级搜索示例 - 限定时间范围
                print("\n🔍 执行时间范围搜索...")
                time_search_result = await session.call_tool(
                    "web_search",
                    {
                        "query": "人工智能最新发展",
                        "count": 5,
                        "freshness": "oneMonth",
                        "summary": False
                    }
                )

                if hasattr(time_search_result, 'content'):
                    time_data = json.loads(time_search_result.content[0].text)
                    if time_data.get('web_pages'):
                        print(f"近一个月的相关结果 ({len(time_data['web_pages'])} 条):")
                        for i, page in enumerate(time_data['web_pages'][:2], 1):
                            print(f"{i}. {page['name']} ({page.get('date_published', 'N/A')})")

                # 域名限定搜索示例
                print("\n🔍 执行域名限定搜索...")
                domain_search_result = await session.call_tool(
                    "web_search",
                    {
                        "query": "机器学习",
                        "count": 3,
                        "include_domains": "zhihu.com|csdn.net",
                        "summary": False
                    }
                )

                if hasattr(domain_search_result, 'content'):
                    domain_data = json.loads(domain_search_result.content[0].text)
                    if domain_data.get('web_pages'):
                        print(f"限定域名的搜索结果 ({len(domain_data['web_pages'])} 条):")
                        for page in domain_data['web_pages']:
                            print(f"- {page['name']} ({page['display_url']})")

    except Exception as e:
        print(f"❌ 连接失败: {e}")
        print("\n请确保:")
        print("1. 服务器正在运行 (python web_search_server.py)")
        print("2. 服务器 URL 正确")
        print("3. API Token 正确")
        print("4. BOCHA_API_KEY 环境变量已设置")

async def test_search_scenarios():
    """展示不同的搜索场景"""
    print("\n" + "="*60)
    print("博查AI搜索场景示例:")
    print("="*60)

    scenarios = [
        {
            "name": "技术新闻搜索",
            "params": {
                "query": "ChatGPT最新功能",
                "count": 5,
                "freshness": "oneWeek",
                "summary": False
            }
        },
        {
            "name": "学术研究搜索",
            "params": {
                "query": "深度学习在自然语言处理中的应用",
                "count": 3,
                "include_domains": "arxiv.org|edu.cn",
                "summary": False
            }
        },
        {
            "name": "排除特定网站",
            "params": {
                "query": "Python Web开发框架",
                "count": 5,
                "exclude_domains": "csdn.net|blog.csdn.net",
                "summary": False
            }
        }
    ]

    server_url = os.getenv("MCP_SERVER_URL", "http://localhost:8000/mcp")
    api_token = os.getenv("MCP_API_TOKEN", "your-secret-token-here")

    for scenario in scenarios:
        print(f"\n场景: {scenario['name']}")
        print("请求参数:")
        for key, value in scenario['params'].items():
            print(f"  {key}: {value}")

async def test_with_curl():
    """展示如何使用 curl 测试服务器"""
    server_url = os.getenv("MCP_SERVER_URL", "http://localhost:8000")
    api_token = os.getenv("MCP_API_TOKEN", "your-secret-token-here")

    print("\n" + "="*50)
    print("CURL 测试示例:")
    print("="*50)

    print(f"\n1. 健康检查:")
    print(f'curl -H "Authorization: Bearer {api_token}" {server_url}/health')

    print(f"\n2. 测试 MCP 连接:")
    print(f'curl -H "Authorization: Bearer {api_token}" -H "Content-Type: application/json" -d \'{{"jsonrpc":"2.0","id":1,"method":"initialize","params":{{"protocolVersion":"2024-11-05","capabilities":{{}},"clientInfo":{{"name":"test-client","version":"1.0.0"}}}}}}\' {server_url}/mcp')

    print(f"\n3. 列出工具:")
    print(f'curl -H "Authorization: Bearer {api_token}" -H "Content-Type: application/json" -d \'{{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{{}}}}\' {server_url}/mcp')

    print(f"\n4. 执行搜索:")
    search_payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "web_search",
            "arguments": {
                "query": "人工智能发展",
                "count": 3,
                "summary": False
            }
        }
    }
    print(f'curl -H "Authorization: Bearer {api_token}" -H "Content-Type: application/json" -d \'{json.dumps(search_payload, ensure_ascii=False)}\' {server_url}/mcp')

if __name__ == "__main__":
    print("Web Search MCP Server 客户端示例 (博查AI版本)")
    print("="*60)

    # 运行客户端示例
    asyncio.run(main())

    # 显示搜索场景
    asyncio.run(test_search_scenarios())

    # 显示 curl 测试命令
    asyncio.run(test_with_curl())