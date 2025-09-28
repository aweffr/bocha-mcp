"""
Web Search MCP Server - 实现 web search 接口的 streamable HTTP 格式 MCP server
支持通过 header 中的固定 token 进行鉴权
"""

from mcp.server.fastmcp import FastMCP
import httpx
import os
import json
import logging
from typing import Dict, Any, Optional
from fastapi import Request, HTTPException, Depends
from fastapi.security import APIKeyHeader
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 创建 FastMCP 实例
mcp = FastMCP("WebSearch Server", stateless_http=True)

# 配置 API Key 鉴权
API_KEY_NAME = "Authorization"
api_key_header = APIKeyHeader(name=API_KEY_NAME, auto_error=False)

# 从环境变量获取预期的 API token
EXPECTED_TOKEN = os.getenv("MCP_API_TOKEN", "your-default-token-here")

class TokenMiddleware(BaseHTTPMiddleware):
    """Token 认证中间件"""

    async def dispatch(self, request: Request, call_next):
        # 跳过健康检查和 OPTIONS 请求
        if request.url.path in ["/health", "/docs", "/openapi.json", "/redoc"] or request.method == "OPTIONS":
            return await call_next(request)

        # 检查 Authorization header
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            raise HTTPException(
                status_code=401,
                detail="Missing or invalid authorization header. Use: Bearer <token>"
            )

        token = auth_header.split(" ")[1]
        if token != EXPECTED_TOKEN:
            raise HTTPException(
                status_code=401,
                detail="Invalid API token"
            )

        logger.info(f"Request authenticated: {request.method} {request.url.path}")
        return await call_next(request)

@mcp.tool()
async def web_search(
    query: str,
    count: int = 10,
    freshness: str = "noLimit",
    summary: bool = False,
    include_domains: Optional[str] = None,
    exclude_domains: Optional[str] = None
) -> Dict[str, Any]:
    """
    使用博查AI Web Search API执行网络搜索

    Args:
        query: 搜索查询字符串
        count: 返回结果数量 (默认: 10, 最大50)
        freshness: 搜索时间范围 (默认: noLimit)
                   可选值: noLimit, oneDay, oneWeek, oneMonth, oneYear, YYYY-MM-DD..YYYY-MM-DD, YYYY-MM-DD
        summary: 是否显示文本摘要 (默认: False)
        include_domains: 限定搜索的网站范围，多个域名用|分隔 (可选)
        exclude_domains: 排除搜索的网站范围，多个域名用|分隔 (可选)

    Returns:
        搜索结果的字典，包含网页、图片等信息
    """
    try:
        return await _search_bocha_ai(
            query=query,
            count=count,
            freshness=freshness,
            summary=summary,
            include_domains=include_domains,
            exclude_domains=exclude_domains
        )
    except Exception as e:
        logger.error(f"Search error: {e}")
        return {
            "query": query,
            "error": f"搜索失败: {str(e)}",
            "results": []
        }

async def _search_bocha_ai(
    query: str,
    count: int = 10,
    freshness: str = "noLimit",
    summary: bool = True,
    include_domains: Optional[str] = None,
    exclude_domains: Optional[str] = None
) -> Dict[str, Any]:
    """使用博查AI Web Search API进行搜索"""

    # 获取API key
    api_key = os.getenv("BOCHA_API_KEY")
    if not api_key:
        return {
            "query": query,
            "error": "BOCHA_API_KEY environment variable not set",
            "results": []
        }

    # 构建请求体
    payload = {
        "query": query,
        "freshness": freshness,
        "summary": summary,
        "count": max(1, min(count, 50))  # API支持1-50条结果
    }

    # 添加可选参数，清理空白字符
    if include_domains:
        payload["include"] = include_domains.strip()
    if exclude_domains:
        payload["exclude"] = exclude_domains.strip()

    # API配置
    search_url = "https://api.bochaai.com/v1/web-search"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(search_url, json=payload, headers=headers)

        # 检查响应状态
        if response.status_code != 200:
            error_text = response.text
            logger.error(f"API error {response.status_code}: {error_text}")
            return {
                "query": query,
                "error": f"API请求失败 (HTTP {response.status_code}): {error_text}",
                "results": []
            }

        response.raise_for_status()
        data = response.json()

        # 处理响应数据
        result = {
            "query": query,
            "search_engine": "bocha_ai",
            "api_response": data,
            "total_results": 0,
            "web_pages": [],
            "images": []
        }

        # 解析网页结果
        if data.get("code") == 200 and "data" in data:
            search_data = data["data"]

            # 网页结果
            if "webPages" in search_data and "value" in search_data["webPages"]:
                web_pages = search_data["webPages"]["value"]
                result["total_results"] = search_data["webPages"].get("totalEstimatedMatches", 0)

                for page in web_pages:
                    web_page = {
                        "id": page.get("id"),
                        "name": page.get("name"),
                        "url": page.get("url"),
                        "display_url": page.get("displayUrl"),
                        "snippet": page.get("snippet"),
                        "summary": page.get("summary"),
                        "site_name": page.get("siteName"),
                        "site_icon": page.get("siteIcon"),
                        "date_published": page.get("datePublished"),
                        "date_last_crawled": page.get("dateLastCrawled"),
                        "cached_page_url": page.get("cachedPageUrl"),
                        "language": page.get("language"),
                        "is_family_friendly": page.get("isFamilyFriendly"),
                        "is_navigational": page.get("isNavigational")
                    }
                    result["web_pages"].append(web_page)

            # 图片结果
            if "images" in search_data and "value" in search_data["images"]:
                images = search_data["images"]["value"]

                for image in images:
                    image_result = {
                        "web_search_url": image.get("webSearchUrl"),
                        "name": image.get("name"),
                        "thumbnail_url": image.get("thumbnailUrl"),
                        "date_published": image.get("datePublished"),
                        "content_url": image.get("contentUrl"),
                        "host_page_url": image.get("hostPageUrl"),
                        "content_size": image.get("contentSize"),
                        "encoding_format": image.get("encodingFormat"),
                        "host_page_display_url": image.get("hostPageDisplayUrl"),
                        "width": image.get("width"),
                        "height": image.get("height")
                    }
                    result["images"].append(image_result)
        else:
            # API返回错误
            error_msg = data.get("msg", "Unknown error")
            result["error"] = f"API错误: {error_msg}"

        return result

@mcp.tool()
async def get_search_info() -> Dict[str, Any]:
    """
    获取博查AI Web Search API的信息和配置

    Returns:
        API信息和配置参数说明
    """
    return {
        "search_provider": {
            "name": "bocha_ai",
            "description": "博查AI Web Search API - 提供高质量的网页搜索结果，支持文本摘要",
            "api_endpoint": "https://api.bochaai.com/v1/web-search",
            "api_documentation": "https://open.bochaai.com"
        },
        "parameters": {
            "query": {
                "type": "string",
                "required": True,
                "description": "搜索查询字符串"
            },
            "count": {
                "type": "integer",
                "default": 10,
                "range": [1, 50],
                "description": "返回结果数量，最大50条"
            },
            "freshness": {
                "type": "string",
                "default": "noLimit",
                "options": [
                    "noLimit", "oneDay", "oneWeek", "oneMonth", "oneYear",
                    "YYYY-MM-DD..YYYY-MM-DD", "YYYY-MM-DD"
                ],
                "description": "搜索时间范围"
            },
            "summary": {
                "type": "boolean",
                "default": False,
                "description": "是否显示文本摘要"
            },
            "include_domains": {
                "type": "string",
                "required": False,
                "description": "限定搜索的网站范围，多个域名用|分隔，最多20个"
            },
            "exclude_domains": {
                "type": "string",
                "required": False,
                "description": "排除搜索的网站范围，多个域名用|分隔，最多20个"
            }
        },
        "response_format": {
            "web_pages": [
                "id", "name", "url", "display_url", "snippet", "summary",
                "site_name", "site_icon", "date_published", "date_last_crawled",
                "cached_page_url", "language", "is_family_friendly", "is_navigational"
            ],
            "images": [
                "web_search_url", "name", "thumbnail_url", "date_published",
                "content_url", "host_page_url", "content_size", "encoding_format",
                "host_page_display_url", "width", "height"
            ]
        },
        "environment_variables": {
            "BOCHA_API_KEY": {
                "required": True,
                "description": "博查AI API密钥，从 https://open.bochaai.com 获取"
            }
        }
    }

# 创建 FastAPI 应用实例
app = mcp.streamable_http_app()

# 添加 CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 添加 Token 认证中间件
app.add_middleware(TokenMiddleware)

# 添加健康检查端点
@app.get("/health")
async def health_check():
    """健康检查端点"""
    return {
        "status": "healthy",
        "service": "web-search-mcp-server",
        "version": "1.0.0"
    }

if __name__ == "__main__":
    # 检查环境变量
    if EXPECTED_TOKEN == "your-default-token-here":
        logger.warning("使用默认 token，请设置 MCP_API_TOKEN 环境变量")

    api_key = os.getenv("BOCHA_API_KEY")
    if not api_key:
        logger.error("BOCHA_API_KEY 环境变量未设置，搜索功能将无法使用")
        logger.error("请从 https://open.bochaai.com 获取 API key")

    logger.info("启动 Web Search MCP Server (博查AI)")
    logger.info(f"Expected MCP token: {EXPECTED_TOKEN}")
    logger.info(f"Bocha API Key configured: {'Yes' if api_key else 'No'}")

    # 使用 streamable HTTP 传输
    mcp.run(transport="streamable-http")