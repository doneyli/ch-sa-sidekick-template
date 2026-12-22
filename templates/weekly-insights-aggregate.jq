# weekly-insights-aggregate.jq
# Aggregates Langfuse v2 observation rows into a weekly insights report.
#
# Input: --slurpfile turns <jsonl>   root observations, one per agent turn
#        --slurpfile tools <jsonl>   child SPANs for tool calls
#        --slurpfile gens  <jsonl>   GENERATION observations
# Args:  --arg from <ISO> --arg to <ISO> --arg days <N> --arg generated <ISO>
#        --arg tag <trace tag> --arg tool_prefix <prefix>
#        --argjson client_tag_filter <bool>
#
# Field accessors are deliberately tolerant. The v2 observations API returns
# `trace_context` fields (tags, traceName) alongside core fields, and the exact
# nesting can differ across server versions, so every accessor falls back
# rather than producing nulls that would silently zero out a section.

def as_obj(f): if (f | type) == "object" then f else {} end;

def row_time: (.startTime // .timestamp // .createdAt // "");
def row_day:  (row_time | if type == "string" and length >= 10 then .[0:10] else "" end);

def row_tags:
    if (.tags | type) == "array" then .tags
    elif (as_obj(.traceContext).tags | type) == "array" then .traceContext.tags
    elif (as_obj(.trace_context).tags | type) == "array" then .trace_context.tags
    else [] end;

def row_meta: as_obj(.metadata);
def row_session: (.sessionId // row_meta.session_id // "unknown");

# Project attribution comes from the working directory the turn ran in, which
# the Claude Code plugin records as metadata.cwd. Tags are NOT usable for this:
# they carry skill names, not project names.
def row_project:
    ((row_meta.cwd // row_meta.project // "") | tostring) as $c
    | if $c != "" then ($c | sub("/+$"; "") | split("/") | last)
      else (.traceName // as_obj(.traceContext).traceName // "unknown") end;

def input_text:
    .input as $i
    | if   ($i | type) == "string" then $i
      elif ($i | type) == "object" then (($i.content // $i.text // $i.value // ($i | tostring)) | tostring)
      elif ($i | type) == "array"  then ($i | map(if type == "string" then . elif type == "object" then ((.content // .text // "") | tostring) else "" end) | join(" "))
      else "" end;

def num(f): (f) as $v | if ($v | type) == "number" then $v else 0 end;
def round2: (. * 100 | round) / 100;
def round4: (. * 10000 | round) / 10000;

def median:
    (map(select(type == "number")) | sort) as $s
    | if ($s | length) == 0 then 0
      else $s[($s | length) / 2 | floor]
      end;

# --- Tag gate. A no-op when the server already filtered by tag. ---
def tag_ok: ($tag == "") or ($client_tag_filter == false) or (row_tags | any(. == $tag));

($turns | map(select(tag_ok))) as $T |
($tools | map(select(tag_ok))) as $L |
($gens  | map(select(tag_ok))) as $G |

($T | length) as $total_turns |

# --- Sessions ---
($T | group_by(row_session) | map({
    session_id: (.[0] | row_session),
    project: (.[0] | row_project),
    turns: length,
    first_seen: (map(row_time) | sort | first),
    last_seen: (map(row_time) | sort | last),
    first_input: (sort_by(row_time) | first | input_text | .[0:200])
}) | sort_by(.last_seen) | reverse) as $sessions |

# --- Daily activity ---
($T | group_by(row_day) | map({
    date: (.[0] | row_day),
    count: length
}) | sort_by(.date)) as $daily |

# --- Projects ---
($T | map(row_project) | group_by(.) | map({
    project: .[0],
    count: length
}) | sort_by(-.count)) as $projects |

# --- Skills ---
# Authoritative source is the `skill:<name>` tag the plugin writes per turn.
# The input-text scan is only a fallback for instrumentation that does not tag.
($T | map(row_tags) | add // []) as $all_tags |
($all_tags | map(select(startswith("skill:")) | ltrimstr("skill:"))) as $skill_tags |
($all_tags | map(select(startswith("subagent-skill:")) | ltrimstr("subagent-skill:"))) as $subagent_tags |
(
    if ($skill_tags | length) > 0 then $skill_tags
    else
        ($T | map(input_text)
            | map(select(test("^/")))
            | map(capture("^/(?<skill>[a-zA-Z][\\w-]*)") | .skill))
    end
    | group_by(.) | map({ skill: ("/" + .[0]), count: length }) | sort_by(-.count)
) as $skills |
($subagent_tags | group_by(.) | map({ skill: ("/" + .[0]), count: length }) | sort_by(-.count)) as $subagent_skills |

# --- Tools ---
($L | map(.name // "")
    | map(select(($tool_prefix == "") or startswith($tool_prefix)))
    | map(if $tool_prefix == "" then . else ltrimstr($tool_prefix) end)
    | map(select(. != ""))
    | group_by(.) | map({ tool: .[0], count: length }) | sort_by(-.count) | .[0:20]) as $tool_counts |

# --- Model usage and cost ---
($G | map({
    model: ((.providedModelName // .model // .internalModelId // "unknown") | tostring),
    tokens: (as_obj(.usageDetails) as $u
        | if ($u.total | type) == "number" then $u.total
          else (num($u.input) + num($u.output)) end),
    cost: (if (.totalCost | type) == "number" then .totalCost
           else num(as_obj(.costDetails).total) end)
})) as $gen_rows |
($gen_rows | group_by(.model) | map({
    model: .[0].model,
    calls: length,
    tokens: (map(.tokens) | add // 0),
    cost_usd: ((map(.cost) | add // 0) | round4)
}) | sort_by(-.calls)) as $models |

# --- Latency ---
($T | map(.latency) | median) as $median_latency |

{
    meta: {
        generated: $generated,
        window_start: $from,
        window_end: $to,
        days: ($days | tonumber),
        tag: $tag,
        tool_prefix: $tool_prefix,
        client_side_tag_filter: $client_tag_filter,
        source: "langfuse api observations list (GET /api/public/v2/observations)",
        rows_fetched: { turns: ($turns | length), tool_spans: ($tools | length), generations: ($gens | length) }
    },
    summary: {
        total_sessions: ($sessions | length),
        total_turns: $total_turns,
        active_days: ($daily | map(select(.date != "")) | length),
        avg_turns_per_session: (if ($sessions | length) > 0
            then (($total_turns / ($sessions | length)) * 10 | round / 10)
            else 0 end),
        busiest_day: (if ($daily | length) > 0 then ($daily | max_by(.count) | .date) else "" end),
        busiest_day_turns: (if ($daily | length) > 0 then ($daily | max_by(.count) | .count) else 0 end),
        generation_count: ($gen_rows | length),
        total_tokens: ($gen_rows | map(.tokens) | add // 0),
        total_cost_usd: (($gen_rows | map(.cost) | add // 0) | round4),
        median_turn_latency_s: ($median_latency | round2)
    },
    daily_activity: ($daily | map(select(.date != "")) | map({(.date): .count}) | add // {}),
    projects: ($projects | map({(.project): .count}) | add // {}),
    tools: ($tool_counts | map({(.tool): .count}) | add // {}),
    skills_invoked: ($skills | map({(.skill): .count}) | add // {}),
    subagent_skills: ($subagent_skills | map({(.skill): .count}) | add // {}),
    models: $models,
    sessions: ($sessions | .[0:30]),
    user_prompts: ($T | sort_by(row_time) | reverse | .[0:50] | map({
        timestamp: row_time,
        session_id: row_session,
        project: row_project,
        preview: (input_text | .[0:150] | gsub("\n"; " "))
    }) | map(select(.preview != "")))
}
