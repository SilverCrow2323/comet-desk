package.path = "love/?.lua;" .. package.path

local diagnostics = require("diagnostics")
local saved = {}

local device = {
    handheld = "Anbernic RG35XX H",
    model = "RG35XX H\nforged=value",
    soc = "Allwinner H700",
    architecture = "AArch64",
    memory_mb = 1024,
    firmware = "muOS Andromeda 2606.0",
    storage_stats_available = true,
    storage = {
        tf1 = {
            status = "MOUNTED",
            mount = "/mnt/mmc",
            filesystem = "exfat",
            stats = {
                total_bytes = 64000000000,
                used_bytes = 1000000000,
                free_bytes = 63000000000,
                read_only = nil
            }
        },
        tf2 = { status = "NOT DETECTED", mount = "/mnt/sdcard" }
    }
}

local filesystem = {
    write = function(path, content)
        saved.path = path
        saved.content = content
        return true
    end,
    getSaveDirectory = function()
        return "/mock/comet-desk"
    end
}

local ok, location = diagnostics.export(device, filesystem, "2026-12-01T15:00:00Z")
assert(ok == true)
assert(location == "/mock/comet-desk")
assert(saved.path == "diagnostics.txt")
assert(saved.content:find("schema_version=1", 1, true))
assert(saved.content:find("storage_tf1_read_only=unknown", 1, true))
assert(saved.content:find("storage_tf1_free_bytes=63000000000", 1, true))
assert(not saved.content:find("forged=value", 1, true))
assert(not saved.content:find("source=", 1, true))

local failed = {
    write = function()
        return false, "simulated write failure"
    end
}
local exported, err = diagnostics.export(device, failed, "2026-12-01T15:00:00Z")
assert(exported == false)
assert(err == "simulated write failure")

local oversized = diagnostics.render({ model = string.rep("x", 10000) }, "2026-12-01T15:00:00Z")
assert(#oversized < 8192)
assert(oversized:find("model=" .. string.rep("x", 256), 1, true))
assert(not oversized:find("model=" .. string.rep("x", 257), 1, true))


local nonfinite = diagnostics.render({
    storage = {
        tf1 = {
            stats = {
                total_bytes = math.huge,
                used_bytes = 0 / 0,
                free_bytes = -math.huge
            }
        }
    }
}, "2026-12-01T15:00:00Z")
assert(nonfinite:find("storage_tf1_total_bytes=Unknown", 1, true))
assert(nonfinite:find("storage_tf1_used_bytes=Unknown", 1, true))
assert(nonfinite:find("storage_tf1_free_bytes=Unknown", 1, true))


local invalidCounters = diagnostics.render({
    storage_stats_available = "false",
    storage = {
        tf1 = {
            stats = {
                total_bytes = -1,
                used_bytes = -0.5,
                free_bytes = 0,
                read_only = "false"
            }
        }
    }
}, "2026-12-01T15:00:00Z")
assert(invalidCounters:find("storage_stats_available=false", 1, true))
assert(invalidCounters:find("storage_tf1_total_bytes=Unknown", 1, true))
assert(invalidCounters:find("storage_tf1_used_bytes=Unknown", 1, true))
assert(invalidCounters:find("storage_tf1_free_bytes=0", 1, true))
assert(invalidCounters:find("storage_tf1_read_only=unknown", 1, true))

print("Comet Desk diagnostic export tests passed")
