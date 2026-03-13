#!/usr/bin/env python3
"""
Canvas CLI - A command-line tool for Boise State Canvas LMS.
Endpoints used:
  - GET /api/v1/courses
  - GET /api/v1/courses/:id/assignments
  - GET /api/v1/courses/:id/enrollments
"""

import os
import sys
import argparse
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table
from rich import box
from rich.text import Text
from rich.panel import Panel

load_dotenv()

CANVAS_BASE_URL = os.getenv("CANVAS_BASE_URL", "https://boisestatecanvas.instructure.com")
CANVAS_API_TOKEN = os.getenv("CANVAS_API_TOKEN", "")

console = Console()


def get_headers():
    if not CANVAS_API_TOKEN:
        console.print("[bold red]Error:[/bold red] CANVAS_API_TOKEN is not set. "
                      "Please create a .env file with your token.")
        sys.exit(1)
    return {"Authorization": f"Bearer {CANVAS_API_TOKEN}"}


def paginate(url, params=None):
    """Follow Canvas Link headers to retrieve all pages of results."""
    results = []
    params = params or {}
    params.setdefault("per_page", 50)

    while url:
        try:
            resp = requests.get(url, headers=get_headers(), params=params, timeout=15)
            resp.raise_for_status()
        except requests.exceptions.ConnectionError:
            console.print("[bold red]Error:[/bold red] Could not connect to Canvas. "
                          "Check your internet connection and CANVAS_BASE_URL.")
            sys.exit(1)
        except requests.exceptions.HTTPError as e:
            if resp.status_code == 401:
                console.print("[bold red]Error 401:[/bold red] Invalid or expired token. "
                              "Regenerate your Canvas token and update .env.")
            else:
                console.print(f"[bold red]HTTP Error {resp.status_code}:[/bold red] {e}")
            sys.exit(1)

        results.extend(resp.json())
        params = {}  # Only pass params on first request

        # Follow pagination via Link header
        link_header = resp.headers.get("Link", "")
        url = None
        for part in link_header.split(","):
            if 'rel="next"' in part:
                url = part.split(";")[0].strip().strip("<>")
                break

    return results


def get_active_courses():
    """Fetch all active courses for the current user."""
    url = f"{CANVAS_BASE_URL}/api/v1/courses"
    courses = paginate(url, params={"enrollment_state": "active", "state[]": "available"})
    # Filter out courses without a name (shell enrollments, etc.)
    return [c for c in courses if c.get("name") and not c.get("access_restricted_by_date")]


def cmd_assignments(args):
    """List upcoming assignments across all (or a specific) course, sorted by due date."""
    console.print(Panel("[bold cyan]📚 Canvas Assignment Tracker[/bold cyan]", expand=False))

    courses = get_active_courses()
    if not courses:
        console.print("[yellow]No active courses found.[/yellow]")
        return

    # Filter to specific course if requested
    if args.course:
        query = args.course.lower()
        courses = [c for c in courses if query in c["name"].lower()
                   or query == str(c["id"])]
        if not courses:
            console.print(f"[red]No course matching '{args.course}' found.[/red]")
            return

    now = datetime.now(timezone.utc)
    all_assignments = []

    with console.status("[bold green]Fetching assignments..."):
        for course in courses:
            cid = course["id"]
            cname = course["name"]
            url = f"{CANVAS_BASE_URL}/api/v1/courses/{cid}/assignments"
            assignments = paginate(url, params={
                "order_by": "due_at",
                "bucket": "upcoming" if not args.all else None,
            })
            for a in assignments:
                a["_course_name"] = cname
            all_assignments.extend(assignments)

    # Sort by due date (None due dates go last)
    def due_key(a):
        d = a.get("due_at")
        if d:
            return datetime.fromisoformat(d.replace("Z", "+00:00"))
        return datetime.max.replace(tzinfo=timezone.utc)

    all_assignments.sort(key=due_key)

    if not all_assignments:
        console.print("[yellow]No upcoming assignments found.[/yellow]")
        return

    table = Table(
        title=f"Assignments ({len(all_assignments)} total)",
        box=box.ROUNDED,
        show_lines=True,
        expand=True,
    )
    table.add_column("Due Date", style="bold", min_width=18, no_wrap=True)
    table.add_column("Course", style="cyan", min_width=20)
    table.add_column("Assignment", min_width=30)
    table.add_column("Points", justify="right", min_width=7)
    table.add_column("Status", min_width=10)

    for a in all_assignments:
        due_str = a.get("due_at")
        if due_str:
            due_dt = datetime.fromisoformat(due_str.replace("Z", "+00:00"))
            delta = due_dt - now
            days = delta.days
            due_label = due_dt.strftime("%a %b %d  %I:%M %p")

            if days < 0:
                due_text = Text(due_label, style="dim")
            elif days == 0:
                due_text = Text(f"⚠  TODAY  {due_label}", style="bold red")
            elif days <= 2:
                due_text = Text(due_label, style="bold yellow")
            elif days <= 7:
                due_text = Text(due_label, style="green")
            else:
                due_text = Text(due_label)
        else:
            due_text = Text("No due date", style="dim italic")

        submission = a.get("submission", {}) or {}
        submitted = submission.get("submitted_at")
        graded = submission.get("grade")
        if graded:
            status = Text("✓ Graded", style="bold green")
        elif submitted:
            status = Text("✓ Submitted", style="green")
        else:
            status = Text("Pending", style="yellow")

        pts = a.get("points_possible")
        pts_str = f"{pts:.0f} pts" if pts is not None else "—"

        table.add_row(
            due_text,
            a["_course_name"][:35],
            a.get("name", "Untitled")[:50],
            pts_str,
            status,
        )

    console.print(table)
    console.print("\n[dim]Color key: [red]Due today[/red]  [yellow]Due in 1-2 days[/yellow]  "
                  "[green]Due this week[/green]  [white]Later[/white][/dim]")


def cmd_grades(args):
    """Display current grades for each active course."""
    console.print(Panel("[bold cyan]📊 Canvas Grade Dashboard[/bold cyan]", expand=False))

    courses = get_active_courses()
    if not courses:
        console.print("[yellow]No active courses found.[/yellow]")
        return

    table = Table(
        title="Current Grades",
        box=box.ROUNDED,
        expand=False,
    )
    table.add_column("Course", style="cyan", min_width=35)
    table.add_column("Grade", justify="center", min_width=8)
    table.add_column("Score", justify="center", min_width=10)
    table.add_column("Course ID", justify="right", style="dim", min_width=10)

    with console.status("[bold green]Fetching grades..."):
        for course in courses:
            cid = course["id"]
            url = f"{CANVAS_BASE_URL}/api/v1/courses/{cid}/enrollments"
            enrollments = paginate(url, params={"user_id": "self"})

            grade_str = "—"
            score_str = "—"
            grade_style = "white"

            for enr in enrollments:
                grades = enr.get("grades", {})
                letter = grades.get("final_grade") or grades.get("current_grade")
                score = grades.get("final_score") or grades.get("current_score")
                if letter:
                    grade_str = letter
                    if letter.startswith("A"):
                        grade_style = "bold green"
                    elif letter.startswith("B"):
                        grade_style = "green"
                    elif letter.startswith("C"):
                        grade_style = "yellow"
                    else:
                        grade_style = "red"
                if score is not None:
                    score_str = f"{score:.1f}%"
                break

            table.add_row(
                course["name"][:40],
                Text(grade_str, style=grade_style),
                score_str,
                str(cid),
            )

    console.print(table)


def cmd_courses(args):
    """List all active courses."""
    console.print(Panel("[bold cyan]🎓 Your Active Courses[/bold cyan]", expand=False))

    with console.status("[bold green]Fetching courses..."):
        courses = get_active_courses()

    if not courses:
        console.print("[yellow]No active courses found.[/yellow]")
        return

    table = Table(box=box.SIMPLE_HEAVY, expand=False)
    table.add_column("ID", style="dim", justify="right")
    table.add_column("Course Name", style="cyan")
    table.add_column("Code")

    for c in courses:
        table.add_row(str(c["id"]), c.get("name", "—"), c.get("course_code", "—"))

    console.print(table)
    console.print(f"\n[dim]Found {len(courses)} active courses[/dim]")


def main():
    parser = argparse.ArgumentParser(
        prog="canvas",
        description="Canvas CLI — interact with Canvas LMS from your terminal.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # --- assignments ---
    p_assign = subparsers.add_parser("assignments", aliases=["hw"],
                                     help="List upcoming assignments, sorted by due date")
    p_assign.add_argument("-c", "--course",
                          help="Filter by course name or ID (partial match OK)")
    p_assign.add_argument("-a", "--all", action="store_true",
                          help="Include past/undated assignments, not just upcoming")
    p_assign.set_defaults(func=cmd_assignments)

    # --- grades ---
    p_grades = subparsers.add_parser("grades", aliases=["gpa"],
                                     help="Show current grades for all courses")
    p_grades.set_defaults(func=cmd_grades)

    # --- courses ---
    p_courses = subparsers.add_parser("courses",
                                      help="List all active courses and their IDs")
    p_courses.set_defaults(func=cmd_courses)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
