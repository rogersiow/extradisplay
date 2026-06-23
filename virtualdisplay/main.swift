//
//  main.swift — ExtraDisplay virtual-display helper (macOS).
//
//  Creates a headless virtual display using Apple's private CGVirtualDisplay
//  API and keeps it alive until the process is terminated (Ctrl-C / SIGTERM).
//  macOS treats it like a real second monitor, so you can drag windows onto it
//  and stream it with the ExtraDisplay app — a genuine *extended* desktop on
//  your tablet or car screen rather than a mirror.
//
//  Usage:
//      ./virtualdisplay [--width 1920] [--height 1200] [--refresh 60]
//                       [--hidpi] [--name "ExtraDisplay"]
//
//  Defaults are sized for a Tesla Model 3 / Y center screen (1920×1200).
//

import Foundation
import CoreGraphics

// ── Parse arguments ──────────────────────────────────────────────────────────
var width: UInt32 = 1920
var height: UInt32 = 1200
var refresh: Double = 60
var hidpi = false
var name = "ExtraDisplay"

var args = Array(CommandLine.arguments.dropFirst())
var i = 0
while i < args.count {
    let arg = args[i]
    func nextValue() -> String? { i += 1; return i < args.count ? args[i] : nil }
    switch arg {
    case "--width":   if let v = nextValue(), let n = UInt32(v) { width = n }
    case "--height":  if let v = nextValue(), let n = UInt32(v) { height = n }
    case "--refresh": if let v = nextValue(), let n = Double(v) { refresh = n }
    case "--hidpi":   hidpi = true
    case "--name":    if let v = nextValue() { name = v }
    case "-h", "--help":
        print("usage: virtualdisplay [--width W] [--height H] [--refresh HZ] [--hidpi] [--name NAME]")
        exit(0)
    default:
        break
    }
    i += 1
}

func fail(_ message: String) -> Never {
    FileHandle.standardError.write((message + "\n").data(using: .utf8)!)
    exit(1)
}

// ── Build the descriptor ─────────────────────────────────────────────────────
let descriptor = CGVirtualDisplayDescriptor()
descriptor.queue = DispatchQueue.global(qos: .userInteractive)
descriptor.name = name
descriptor.maxPixelsWide = width
descriptor.maxPixelsHigh = height
// Physical size only influences the reported DPI; ~95 ppi keeps text sensible.
descriptor.sizeInMillimeters = CGSize(width: Double(width) / 3.78,
                                      height: Double(height) / 3.78)
descriptor.productID = 0x1234
descriptor.vendorID = 0x3456
descriptor.serialNum = 0x0001
descriptor.terminationHandler = { _, _ in
    // Fired if the system tears the display down on its own.
}

guard let display = CGVirtualDisplay(descriptor: descriptor) else {
    fail("Failed to create the virtual display (CGVirtualDisplay returned nil).")
}

// ── Apply the mode ───────────────────────────────────────────────────────────
let settings = CGVirtualDisplaySettings()
settings.hiDPI = hidpi ? 1 : 0
settings.modes = [CGVirtualDisplayMode(width: width, height: height, refreshRate: refresh)]

guard display.applySettings(settings) else {
    fail("Failed to apply settings to the virtual display.")
}

// Keep a strong reference for the lifetime of the process so the display sticks.
let liveDisplay = display
print("ExtraDisplay virtual display ready  (displayID \(liveDisplay.displayID), \(width)×\(height)@\(Int(refresh))Hz\(hidpi ? ", HiDPI" : ""))")
print("Leave this running; press Ctrl-C to remove the display.")
fflush(stdout)

// ── Clean teardown on SIGINT / SIGTERM ───────────────────────────────────────
// Ignore the default disposition first so our dispatch sources receive them.
signal(SIGINT, SIG_IGN)
signal(SIGTERM, SIG_IGN)

// Hold references so ARC doesn't release the signal sources before they fire.
var signalSources: [DispatchSourceSignal] = []
for sig in [SIGINT, SIGTERM] {
    let source = DispatchSource.makeSignalSource(signal: sig, queue: .main)
    source.setEventHandler { exit(0) }   // process exit removes the display
    source.resume()
    signalSources.append(source)
}

RunLoop.main.run()
