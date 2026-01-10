"""Rules management with interactive wizard."""

from pathlib import Path
from typing import Optional

import click
import yaml
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich.table import Table
from rich.syntax import Syntax

from yt.config import settings

console = Console()

DEFAULT_RULES_FILE = Path("rules.yaml")


def load_rules(path: Path) -> dict:
    """Load rules from YAML file."""
    if not path.exists():
        return {"rules": [], "default": None}
    
    with open(path) as f:
        data = yaml.safe_load(f) or {}
    
    # Normalize structure
    if "rules" not in data:
        data["rules"] = []
    return data


def save_rules(path: Path, data: dict) -> None:
    """Save rules to YAML file."""
    with open(path, "w") as f:
        yaml.dump(data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)


def rules_to_dict(data: dict) -> dict[str, str]:
    """Convert YAML rules to flat dict for organize command."""
    result = {}
    for rule in data.get("rules", []):
        keywords = rule.get("keywords", [])
        target = rule.get("target", "")
        if keywords and target:
            # Join keywords with | for OR matching
            pattern = "|".join(keywords)
            result[pattern] = target
    
    if data.get("default"):
        result["_default"] = data["default"]
    
    return result


# --- Click Commands ---

@click.group()
def rules():
    """Manage keyword→playlist rules."""
    pass


@rules.command("show")
@click.option("--file", "-f", "file_path", default="rules.yaml", help="Rules file path")
def show(file_path: str):
    """Show current rules."""
    path = Path(file_path)
    
    if not path.exists():
        console.print(f"[yellow]No rules file found at {path}[/yellow]")
        console.print("Run [bold]yt rules add[/bold] to create one.")
        return
    
    data = load_rules(path)
    
    # Display as table
    table = Table(title=f"📋 Rules from {path}", show_header=True)
    table.add_column("#", style="dim", width=3)
    table.add_column("Keywords", style="cyan")
    table.add_column("Target Playlist", style="green")
    
    for i, rule in enumerate(data.get("rules", []), 1):
        keywords = ", ".join(rule.get("keywords", []))
        target = rule.get("target", "")
        table.add_row(str(i), keywords, target)
    
    console.print(table)
    
    if data.get("default"):
        console.print(f"\n[dim]Default:[/dim] [yellow]{data['default']}[/yellow]")
    
    # Show raw YAML
    console.print("\n[dim]Raw YAML:[/dim]")
    yaml_str = yaml.dump(data, default_flow_style=False, allow_unicode=True, sort_keys=False)
    console.print(Syntax(yaml_str, "yaml", theme="monokai"))


@rules.command("add")
@click.option("--file", "-f", "file_path", default="rules.yaml", help="Rules file path")
def add(file_path: str):
    """Add a new rule interactively."""
    path = Path(file_path)
    data = load_rules(path)
    
    console.print(Panel.fit("➕ Add New Rule", style="bold blue"))
    
    # Get keywords
    console.print("\n[cyan]Enter keywords[/cyan] (comma-separated, e.g.: python, django, flask)")
    keywords_input = Prompt.ask("Keywords")
    keywords = [k.strip().lower() for k in keywords_input.split(",") if k.strip()]
    
    if not keywords:
        console.print("[red]No keywords provided![/red]")
        return
    
    # Get target playlist
    console.print("\n[cyan]Enter target playlist name[/cyan]")
    target = Prompt.ask("Target playlist")
    
    if not target:
        console.print("[red]No target provided![/red]")
        return
    
    # Add rule
    data["rules"].append({
        "keywords": keywords,
        "target": target
    })
    
    # Ask about default
    if not data.get("default"):
        if Confirm.ask("\nSet a default playlist for unmatched videos?"):
            data["default"] = Prompt.ask("Default playlist")
    
    save_rules(path, data)
    console.print(f"\n[green]✅ Rule added! Saved to {path}[/green]")
    
    # Show preview
    console.print(f"\n[dim]New rule:[/dim] {', '.join(keywords)} → {target}")


@rules.command("edit")
@click.option("--file", "-f", "file_path", default="rules.yaml", help="Rules file path")
def edit(file_path: str):
    """Edit an existing rule."""
    path = Path(file_path)
    data = load_rules(path)
    
    if not data.get("rules"):
        console.print("[yellow]No rules to edit. Use 'yt rules add' first.[/yellow]")
        return
    
    # Show current rules
    console.print(Panel.fit("✏️  Edit Rule", style="bold blue"))
    console.print()
    
    for i, rule in enumerate(data["rules"], 1):
        keywords = ", ".join(rule.get("keywords", []))
        target = rule.get("target", "")
        console.print(f"  [dim]{i}.[/dim] {keywords} → [green]{target}[/green]")
    
    console.print(f"  [dim]d.[/dim] Set default playlist")
    console.print(f"  [dim]q.[/dim] Cancel")
    
    # Get choice
    choice = Prompt.ask("\nEdit which rule?", default="q")
    
    if choice.lower() == "q":
        return
    
    if choice.lower() == "d":
        new_default = Prompt.ask("Default playlist", default=data.get("default", ""))
        if new_default:
            data["default"] = new_default
        else:
            data.pop("default", None)
        save_rules(path, data)
        console.print("[green]✅ Default updated![/green]")
        return
    
    try:
        idx = int(choice) - 1
        if idx < 0 or idx >= len(data["rules"]):
            raise ValueError()
    except ValueError:
        console.print("[red]Invalid choice![/red]")
        return
    
    rule = data["rules"][idx]
    
    # Edit keywords
    current_kw = ", ".join(rule.get("keywords", []))
    console.print(f"\n[dim]Current keywords:[/dim] {current_kw}")
    new_kw = Prompt.ask("New keywords (enter to keep)", default="")
    if new_kw:
        rule["keywords"] = [k.strip().lower() for k in new_kw.split(",") if k.strip()]
    
    # Edit target
    console.print(f"[dim]Current target:[/dim] {rule.get('target', '')}")
    new_target = Prompt.ask("New target (enter to keep)", default="")
    if new_target:
        rule["target"] = new_target
    
    # Option to delete
    if Confirm.ask("Delete this rule?", default=False):
        data["rules"].pop(idx)
        console.print("[yellow]Rule deleted![/yellow]")
    
    save_rules(path, data)
    console.print(f"[green]✅ Saved to {path}[/green]")


@rules.command("suggest")
@click.option("--playlist", "-p", required=True, help="Playlist to analyze")
@click.option("--file", "-f", "file_path", default="rules.yaml", help="Rules file path")
@click.option("--min-count", "-n", default=3, help="Minimum keyword occurrences")
def suggest(playlist: str, file_path: str, min_count: int):
    """Suggest new rules based on keyword analysis."""
    from collections import Counter
    from yt.youtube import YouTube
    
    console.print(Panel.fit("💡 Suggest Rules", style="bold blue"))
    
    yt = YouTube()
    if not yt.authenticate():
        console.print("[red]Authentication failed![/red]")
        return
    
    # Resolve playlist
    playlist_id = playlist
    if not playlist.startswith("PL"):
        resolved = yt.get_playlist_id_by_name(playlist)
        if resolved:
            playlist_id = resolved
            console.print(f"[dim]Playlist:[/dim] {playlist}")
        else:
            console.print(f"[red]Playlist '{playlist}' not found![/red]")
            return
    
    console.print("[dim]Fetching videos...[/dim]")
    videos = yt.get_videos(playlist_id)
    
    if not videos:
        console.print("[yellow]Playlist is empty![/yellow]")
        return
    
    # Extract keywords
    all_keywords: list[str] = []
    for v in videos:
        all_keywords.extend(v.extract_keywords())
    
    counter = Counter(all_keywords)
    
    # Load existing rules
    path = Path(file_path)
    data = load_rules(path)
    existing_keywords = set()
    for rule in data.get("rules", []):
        existing_keywords.update(rule.get("keywords", []))
    
    # Find new keyword candidates
    console.print(f"\n[cyan]Keywords appearing ≥{min_count} times:[/cyan]\n")
    
    suggestions = []
    for kw, count in counter.most_common(30):
        if kw in existing_keywords:
            status = "[dim](already in rules)[/dim]"
        else:
            status = "[green](new)[/green]"
            suggestions.append((kw, count))
        console.print(f"  {kw}: {count} {status}")
    
    if not suggestions:
        console.print("\n[yellow]No new keyword suggestions.[/yellow]")
        return
    
    # Offer to add
    console.print()
    if Confirm.ask("Add a new rule from these suggestions?"):
        console.print("\n[cyan]Enter keywords to add[/cyan] (comma-separated)")
        keywords_input = Prompt.ask("Keywords")
        keywords = [k.strip().lower() for k in keywords_input.split(",") if k.strip()]
        
        if keywords:
            target = Prompt.ask("Target playlist")
            if target:
                data["rules"].append({"keywords": keywords, "target": target})
                save_rules(path, data)
                console.print(f"[green]✅ Rule added! Saved to {path}[/green]")
