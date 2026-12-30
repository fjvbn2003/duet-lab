-- Load once with lua-load. Connections and the admin socket must share state.
local service = ...
assert(core.thread == 0 and service, "use lua-load approval.lua TOOL")
local server, node, pending, active
local serial = 0

core.register_init(function()
    local backend = assert(core.backends[service], "missing selected backend")
    for name, candidate in pairs(backend.servers) do
        assert(not server and (name == "A" or name == "B"), "expected exactly one selected server")
        server, node = candidate, name
    end
    assert(server, "no selected server")
end)

local function reset()
    pending, active = nil, nil
end

-- A short outage may end before the next client arrives. Also compare the
-- UP-to-DOWN count on every attempt, in case the event is still queued.
core.event_sub({"SERVER_DOWN"}, function(_, event)
    if event.proxy_name == service then reset() end
end)

local function inspect()
    local stats = server:get_stats()
    local address = server:get_addr()
    local saved = active or pending
    -- During the next probe HAProxy prefixes the previous result with
    -- "* " and reuses check_code for the in-flight HTTP exchanges.
    local passed = stats.check_status == "L7OK" and stats.check_code == 200
    local checking = stats.check_status == "* L7OK"
    if stats.status ~= "UP" or not (passed or checking)
        or type(stats.chkdown) ~= "number" or not address then
        reset()
        return nil
    end
    if saved and (address ~= saved.address or stats.chkdown ~= saved.down) then reset() end
    return {address = address, down = stats.chkdown}
end

local function now()
    local t = core.now()
    return t.sec * 1000000 + t.usec
end

local function current()
    if pending and now() >= pending.expires then pending = nil end
    return inspect()
end

core.register_fetches("duet-approved", function()
    if not active then return false end
    inspect()
    return active ~= nil
end)

local function reply(applet, message)
    applet:send(message .. "\n")
end

core.register_cli({"duet", "status"}, "duet status : show the selected route", function(applet)
    local ok = current()
    local state = active and "OPEN" or pending and "REVIEW" or "HELD"
    reply(applet, state .. " " .. service .. " " .. node .. " " .. server:get_addr()
        .. (ok and " healthy" or " unavailable"))
end)

core.register_cli({"duet", "hold"}, "duet hold : close this route and its sessions", function(applet)
    reset()
    server:shut_sess()
    reply(applet, "HELD")
end)

core.register_cli({"duet", "review"}, "duet review : issue a 60 second reference", function(applet, _, _, extra)
    local snapshot = current()
    if active then return reply(applet, "ALREADY OPEN") end
    pending = nil
    if extra or not snapshot then return reply(applet, "HELD") end
    serial = serial + 1
    local issued = now()
    snapshot.ref = string.format("%d-%d", issued, serial)
    snapshot.expires = issued + 60000000
    pending = snapshot
    reply(applet, "REVIEW " .. service .. " " .. node .. " " .. snapshot.address .. " " .. snapshot.ref)
end)

core.register_cli({"duet", "approve"}, "duet approve TOOL NODE REF : admit clients",
    function(applet, _, _, tool, target, ref, extra)
        local ok = current()
        if active then return reply(applet, "ALREADY OPEN") end
        local reviewed = pending
        pending = nil
        if not ok or not reviewed or tool ~= service or target ~= node or ref ~= reviewed.ref or extra then
            return reply(applet, "HELD")
        end
        active = reviewed
        reply(applet, "OPEN " .. service .. " " .. node)
    end)
