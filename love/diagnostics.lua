-- Comet Desk // bounded, app-local diagnostic report export
local M = {}
local MAX_FIELD_BYTES = 256

local function truncateUtf8(value)
    if #value <= MAX_FIELD_BYTES then return value end
    local text = value:sub(1, MAX_FIELD_BYTES)
    local last = #text
    while last > 0 do
        local byte = text:byte(last)
        if byte < 0x80 or byte >= 0xC0 then break end
        last = last - 1
    end
    if last > 0 then
        local lead = text:byte(last)
        local expected = lead >= 0xF0 and 4 or lead >= 0xE0 and 3 or lead >= 0xC0 and 2 or 1
        if expected > (#text - last + 1) then
            text = text:sub(1, last - 1)
        end
    end
    return text
end

local function clean(value)
    local text = tostring(value or "Unknown")
    text = text:gsub("[%c=]", " ")
    text = text:gsub("%s+", " ")
    return truncateUtf8(text)
end

local function number(value)
    if type(value) ~= "number" or value ~= value or value == math.huge or value == -math.huge or value < 0 then
        return "Unknown"
    end
    return string.format("%.0f", value)
end

local function readOnly(stats)
    if type(stats) ~= "table" or type(stats.read_only) ~= "boolean" then
        return "unknown"
    end
    return stats.read_only and "true" or "false"
end

function M.render(device, generatedAt)
    device = type(device) == "table" and device or {}
    local storage = type(device.storage) == "table" and device.storage or {}
    local lines = {
        "COMET DESK DIAGNOSTICS",
        "schema_version=1",
        "generated_at=" .. clean(generatedAt or os.date("!%Y-%m-%dT%H:%M:%SZ")),
        "probe_read_only=true",
        "handheld=" .. clean(device.handheld),
        "model=" .. clean(device.model),
        "soc=" .. clean(device.soc),
        "architecture=" .. clean(device.architecture),
        "memory_mb=" .. number(device.memory_mb),
        "firmware=" .. clean(device.firmware),
        "storage_stats_available=" .. (device.storage_stats_available == true and "true" or "false"),
    }

    for _, key in ipairs({ "tf1", "tf2" }) do
        local item = type(storage[key]) == "table" and storage[key] or {}
        local stats = type(item.stats) == "table" and item.stats or {}
        lines[#lines + 1] = "storage_" .. key .. "_status=" .. clean(item.status)
        lines[#lines + 1] = "storage_" .. key .. "_mount=" .. clean(item.mount)
        lines[#lines + 1] = "storage_" .. key .. "_filesystem=" .. clean(item.filesystem)
        lines[#lines + 1] = "storage_" .. key .. "_total_bytes=" .. number(stats.total_bytes)
        lines[#lines + 1] = "storage_" .. key .. "_used_bytes=" .. number(stats.used_bytes)
        lines[#lines + 1] = "storage_" .. key .. "_free_bytes=" .. number(stats.free_bytes)
        lines[#lines + 1] = "storage_" .. key .. "_read_only=" .. readOnly(stats)
    end

    return table.concat(lines, "\n") .. "\n"
end

function M.export(device, filesystem, generatedAt)
    if type(filesystem) ~= "table" or type(filesystem.write) ~= "function" then
        return false, "filesystem write unavailable"
    end
    local ok, err = filesystem.write("diagnostics.txt", M.render(device, generatedAt))
    if not ok then
        return false, err or "write failed"
    end
    local location = nil
    if type(filesystem.getSaveDirectory) == "function" then
        location = filesystem.getSaveDirectory()
    end
    return true, location
end

return M
