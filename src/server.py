"""MCP server exposing read-only CRM query tools over stdio."""

from mcp.server.fastmcp import FastMCP

import crm_service

mcp = FastMCP("crm-mcp-server")


@mcp.tool()
def search_contacts(query: str) -> list:
    """Search CRM contacts by first name, last name, email, or company name.

    Matches are case-insensitive substring matches. Useful for questions like
    "find the contact named Alvarez" or "who do we know at Acme Corp".

    Args:
        query: Text to search for across contact name, email, and company name.

    Returns:
        A list of matching contacts, each including which company they belong to.
    """
    return crm_service.search_contacts(query)


@mcp.tool()
def search_deals(query: str = None, stage: str = None) -> list:
    """Search CRM deals by deal/company name and/or pipeline stage.

    Useful for questions like "show me deals with Acme Corp" or
    "what deals are in negotiation".

    Args:
        query: Optional text to search for in the deal name or company name.
        stage: Optional exact pipeline stage to filter by. One of:
            prospecting, qualification, proposal, negotiation, closed_won, closed_lost.

    Returns:
        A list of matching deals sorted by amount, largest first.
    """
    return crm_service.search_deals(query=query, stage=stage)


@mcp.tool()
def get_account_360(company_id: int) -> dict:
    """Get a 360-degree view of a single company: its profile, contacts, deals, and recent activity.

    Useful for questions like "give me the full picture on this account" before
    a call or a QBR.

    Args:
        company_id: The numeric id of the company to look up.

    Returns:
        A dict with `company`, `contacts`, `deals`, and `recent_activities` keys.
    """
    return crm_service.get_account_360(company_id)


@mcp.tool()
def find_stale_deals(days_inactive: int = 14) -> list:
    """Find open deals that have had no logged activity in a given number of days.

    Useful for questions like "which deals are going cold" or
    "what needs follow-up this week". Closed (won/lost) deals are excluded.

    Args:
        days_inactive: Minimum number of days since the last activity for a
            deal to count as stale. Defaults to 14.

    Returns:
        A list of stale open deals, most-stale (or never-touched) first, each
        including days_since_last_activity (null if no activity was ever logged).
    """
    return crm_service.find_stale_deals(days_inactive=days_inactive)


@mcp.tool()
def pipeline_summary() -> dict:
    """Summarize the sales pipeline: deal counts and total value per stage, plus overall weighted value.

    Useful for questions like "how does the pipeline look" or
    "what's our weighted forecast".

    Returns:
        A dict with `by_stage` (list of per-stage counts/totals) and
        `weighted_open_pipeline_value` (sum of amount * probability for open deals).
    """
    return crm_service.pipeline_summary()


if __name__ == "__main__":
    mcp.run(transport="stdio")
