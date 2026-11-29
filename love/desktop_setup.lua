-- Comet Desk // read-only desktop setup preflight.
-- This module selects an existing mount and evaluates evidence only. It never
-- creates directories, stages payloads, changes permissions or installs files.

local M = {}

local SLOT_ORDER = { "tf1", "tf2" }
local SLOT_INFO = {
    tf1 = { label = "TF1", mount = "/mnt/mmc" },
    tf2 = { label = "TF2", mount = "/mnt/sdcard" },
}

local function nonnegative_number(value)
    local number = tonumber(value)
    if not number or number < 0 then return nil end
    return number
end

function M.candidates(storage)
    if type(storage) ~= "table" then storage = {} end
    local result = {}
    for _, id in ipairs(SLOT_ORDER) do
        local source = storage[id]
        if type(source) ~= "table" then source = {} end
        local info = SLOT_INFO[id]
        result[#result + 1] = {
            id = id,
            label = info.label,
            mount = info.mount,
            status = source.status or "NOT DETECTED",
            filesystem = source.filesystem,
            stats = source.stats,
        }
    end
    return result
end

function M.select_candidate(candidates, index)
    if type(candidates) ~= "table" or #candidates == 0 then return nil end
    local selected = math.floor(tonumber(index) or 1)
    selected = ((selected - 1) % #candidates) + 1
    return candidates[selected]
end

function M.can_select(candidate)
    if type(candidate) ~= "table" then return false, "NO TARGET" end
    if candidate.status ~= "MOUNTED" then return false, "NOT MOUNTED" end
    if type(candidate.stats) ~= "table" then return false, "SPACE UNKNOWN" end
    if candidate.stats.read_only == true then return false, "READ ONLY" end
    if candidate.stats.read_only ~= false then return false, "WRITE STATE UNKNOWN" end
    local free = nonnegative_number(candidate.stats.free_bytes or candidate.stats.available_bytes)
    if free == nil then return false, "SPACE UNKNOWN" end
    return true, "TARGET SELECTABLE"
end

function M.preflight(candidate, required_bytes)
    local selectable, reason = M.can_select(candidate)
    if not selectable then return { ready = false, status = reason } end
    local required = nonnegative_number(required_bytes)
    if required == nil or required <= 0 then
        return { ready = false, status = "PAYLOAD SIZE UNKNOWN" }
    end
    local free = nonnegative_number(candidate.stats.free_bytes or candidate.stats.available_bytes)
    if free < required then
        return { ready = false, status = "INSUFFICIENT SPACE", free_bytes = free, required_bytes = required }
    end
    return { ready = true, status = "SPACE OK", free_bytes = free, required_bytes = required }
end

return M
