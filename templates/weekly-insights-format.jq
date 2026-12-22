# weekly-insights-format.jq
# Formats the aggregated JSON into a markdown summary.
# Input: the JSON report from weekly-insights-aggregate.jq
# Args: --arg from_display <str> --arg now_display <str>

def bar: ([., 50] | min) as $n | ("#" * (if $n < 1 then 1 else $n end));
def money: "$" + (. | tostring);

"# Weekly Activity Data - \($from_display) to \($now_display)",
"",
"## Raw Numbers",
"",
"- **Sessions:** \(.summary.total_sessions)",
"- **Total turns:** \(.summary.total_turns)",
"- **Active days:** \(.summary.active_days)/\(.meta.days)",
"- **Avg turns/session:** \(.summary.avg_turns_per_session)",
"- **Busiest day:** \(.summary.busiest_day) (\(.summary.busiest_day_turns) turns)",
"- **Median turn latency:** \(.summary.median_turn_latency_s)s",
"- **Model calls:** \(.summary.generation_count) · **tokens:** \(.summary.total_tokens) · **cost:** \(.summary.total_cost_usd | money)",
"",
(if .meta.client_side_tag_filter then
    "> Note: the server rejected the structured filter, so rows were filtered client-side on the `\(.meta.tag)` tag. Counts are still scoped correctly, but the fetch pulled more than it needed.\n"
 else empty end),
"## Daily Activity",
"",
(if (.daily_activity | length) > 0
    then (.daily_activity | to_entries | sort_by(.key)[] |
        "- **\(.key)**: \(.value) turns \(.value | bar)")
    else "- No activity in the window" end),
"",
"## Projects / Customers",
"",
(if (.projects | length) > 0
    then (.projects | to_entries | sort_by(-.value)[] |
        "- **\(.key)**: \(.value) turns")
    else "- No project attribution available (traces carry no metadata.cwd)" end),
"",
"## Skills Invoked",
"",
(if (.skills_invoked | length) > 0
    then (.skills_invoked | to_entries | sort_by(-.value)[] |
        "- `\(.key)`: \(.value)x")
    else "- No skill invocations detected" end),
"",
(if (.subagent_skills | length) > 0
    then ("### Skills used inside subagents", "",
        (.subagent_skills | to_entries | sort_by(-.value)[] |
            "- `\(.key)`: \(.value)x"), "")
    else empty end),
"## Top Tools Used",
"",
(if (.tools | length) > 0
    then (.tools | to_entries | sort_by(-.value) | .[0:15][] |
        "- **\(.key)**: \(.value)x")
    else "- No tool spans found" end),
"",
"## Models",
"",
(if (.models | length) > 0
    then ("| Model | Calls | Tokens | Cost |",
          "|-------|-------|--------|------|",
        (.models[] |
            "| \(.model) | \(.calls) | \(.tokens) | \(.cost_usd | money) |"))
    else "- No generations found" end),
"",
"## Session Log (most recent first)",
"",
"| When | Project | Turns | First Prompt |",
"|------|---------|-------|-------------|",
(.sessions | .[0:20][] |
    "| \(.last_seen[5:16] | gsub("T"; " ")) | \(.project) | \(.turns) | \(.first_input[0:80] | gsub("\\|"; "/") | gsub("\n"; " ")) |"),
"",
"## User Prompts (for topic analysis)",
"",
(.user_prompts | .[0:30][] |
    "- [\(.timestamp[5:16] | gsub("T"; " "))] **\(.project)**: \(.preview)"),
"",
"---",
"",
"*Source: \(.meta.source) · window \(.meta.window_start) to \(.meta.window_end) · tag `\(.meta.tag)` · rows fetched: \(.meta.rows_fetched.turns) turns, \(.meta.rows_fetched.tool_spans) tool spans, \(.meta.rows_fetched.generations) generations*"
