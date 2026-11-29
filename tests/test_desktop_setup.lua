package.path = "./love/?.lua;" .. package.path
local setup = require("desktop_setup")

local storage = {
    tf1 = {
        status = "MOUNTED",
        filesystem = "ext4",
        stats = { free_bytes = 900, total_bytes = 1200, read_only = false },
    },
    tf2 = {
        status = "MOUNTED",
        filesystem = "exfat",
        stats = { free_bytes = 50, total_bytes = 100, read_only = true },
    },
}

local candidates = setup.candidates(storage)
assert(#candidates == 2)
assert(candidates[1].id == "tf1" and candidates[2].id == "tf2")
assert(setup.select_candidate(candidates, 3).id == "tf1")

local ok, reason = setup.can_select(candidates[1])
assert(ok and reason == "TARGET SELECTABLE")
assert(setup.preflight(candidates[1], nil).status == "PAYLOAD SIZE UNKNOWN")
assert(setup.preflight(candidates[1], 100).ready == true)
assert(setup.preflight(candidates[1], 901).status == "INSUFFICIENT SPACE")

ok, reason = setup.can_select(candidates[2])
assert(not ok and reason == "READ ONLY")
assert(setup.preflight(candidates[2], 10).ready == false)

local unknown = setup.candidates({
    tf1 = { status = "MOUNTED", stats = { free_bytes = 1024 } },
})
ok, reason = setup.can_select(unknown[1])
assert(not ok and reason == "WRITE STATE UNKNOWN")

local absent = setup.candidates({})
ok, reason = setup.can_select(absent[1])
assert(not ok and reason == "NOT MOUNTED")

print("desktop setup preflight tests passed")
