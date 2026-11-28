import os

from mcp.server.mcpserver import MCPServer

from . import tools

mcp = MCPServer("mock-merchant-tools")


@mcp.tool()
async def search_catalog(
    query: str = "",
    category: str | None = None,
    max_price: float | None = None,
    min_price: float | None = None,
    min_rating: float | None = None,
    in_stock_only: bool = True,
    sort: str = "rating_desc",
    limit: int = 10,
) -> dict:
    """Search the mock merchant catalog. Returns products with id, name, price (EUR), stock, avg_rating, attributes.

    max_price is a HARD budget filter enforced in code: no product above max_price is ever returned.
    sort: one of price_asc, price_desc, rating_desc, name.
    """
    return await tools.search_catalog(
        query=query,
        category=category,
        max_price=max_price,
        min_price=min_price,
        min_rating=min_rating,
        in_stock_only=in_stock_only,
        sort=sort,
        limit=limit,
    )


@mcp.tool()
async def get_product_details(product_id: int, review_limit: int = 5) -> dict:
    """Get full details for one product by id, including a sample of customer reviews and avg_rating."""
    return await tools.get_product_details(product_id=product_id, review_limit=review_limit)


@mcp.tool()
async def compare_prices(product_ids: list[int], budget: float | None = None) -> dict:
    """Compare several products side by side (price, rating, stock, attributes).

    If budget is given, products above the budget are hard-filtered out and listed under excluded_over_budget.
    """
    return await tools.compare_prices(product_ids=product_ids, budget=budget)


if __name__ == "__main__":
    mcp.run(
        transport="streamable-http",
        host=os.environ.get("MCP_HOST", "0.0.0.0"),
        port=int(os.environ.get("MCP_PORT", "8001")),
        streamable_http_path=os.environ.get("MCP_PATH", "/mcp"),
    )
