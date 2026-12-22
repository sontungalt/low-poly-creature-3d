-- Optional ModuleScript for a local Studio Play test. No gameplay code or uploads.
-- Adapter callbacks start() and release() should return immediately. reset() must be safe on failure.
local RunService = game:GetService("RunService")
local LogService = game:GetService("LogService")
local HttpService = game:GetService("HttpService")
local running = false

return function(adapter, options)
    assert(RunService:IsStudio() and RunService:IsRunning() and RunService:IsClient(), "Studio Play client only")
    assert(not running, "A playtest is already running")
    options = options or {}
    local hold = options.hold or 1.25
    local sustain = options.sustain or 1.5
    local fade = options.fade or 0.8
    assert(hold > 0 and sustain > 0 and fade >= 0, "Invalid timing")
    local frames, errors, captures = {}, {}, {}
    local startTime = os.clock()
    local function record(message)
        if #errors < 10 then
            table.insert(errors, string.sub(tostring(message), 1, 240))
        end
    end
    local connection = LogService.MessageOut:Connect(function(message, kind)
        if kind == Enum.MessageType.MessageError then
            record(message)
        end
    end)
    running = true
    local function mark(label, deadline)
        local delay = deadline - os.clock()
        if delay > 0 then task.wait(delay) end
        table.insert(frames, {label = label, seconds = os.clock() - startTime})
        if options.capture then
            local ok, err = pcall(function()
                game:GetService("CaptureService"):CaptureScreenshot(function(contentId)
                    captures[label] = contentId
                end)
            end)
            if not ok then record(err) end
        end
    end
    local ok, err = pcall(function()
        adapter.start()
        mark("charge", startTime + hold * 0.4)
        mark("charged", startTime + hold * 0.96)
        local remaining = startTime + hold - os.clock()
        if remaining > 0 then task.wait(remaining) end
        local releaseTime = os.clock()
        adapter.release()
        mark("release", releaseTime + math.min(0.12, sustain * 0.25))
        mark("sustain", releaseTime + sustain * 0.6)
        mark("cutoff", releaseTime + sustain)
        mark("recovery", releaseTime + sustain + fade)
    end)
    if not ok then record(err) end
    local cleaned, reason = pcall(adapter.reset)
    if not cleaned then record(reason) end
    connection:Disconnect()
    running = false
    local summary = {frames = frames, errors = errors}
    print(HttpService:JSONEncode(summary))
    return summary, captures
end
