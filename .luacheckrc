-- Lint settings for the Coach Claude addon (ESO runs Lua 5.1).
std = "lua51"
max_line_length = false
-- The addon's own globals: the namespace, the plan file the coach writes, and SavedVariables.
globals = { "CoachClaude", "CoachClaude_Tasks", "CoachClaude_SV", "SLASH_COMMANDS" }  -- SLASH_COMMANDS: ESO slash-command registry
-- The ESO client provides thousands of API globals (GetItemLink, EVENT_MANAGER, ZO_*...).
-- Reads of undefined globals (113) are therefore not reported; every other check applies.
ignore = { "113" }
exclude_files = { "scripts/**" }
