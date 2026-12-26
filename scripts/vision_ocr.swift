import Foundation
import Vision
import AppKit

// 用法: vision_ocr <image> [<image> ...]
// 输出每行: x,y,w,h<TAB>文本  （坐标是 0~1 归一化，原点左下）
let args = CommandLine.arguments
guard args.count > 1 else { print("usage: vision_ocr img..."); exit(1) }

for path in args.dropFirst() {
    guard let img = NSImage(contentsOfFile: path),
          let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
        print("ERR \(path)"); continue
    }
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.recognitionLanguages = ["zh-Hans", "en-US"]
    req.usesLanguageCorrection = false
    let handler = VNImageRequestHandler(cgImage: cg, options: [:])
    do { try handler.perform([req]) } catch { print("ERR \(path) \(error)"); continue }
    print("FILE \(path)")
    for obs in (req.results ?? []) {
        guard let c = obs.topCandidates(1).first else { continue }
        let b = obs.boundingBox
        print(String(format: "%.4f\t%.4f\t%.4f\t%.4f\t%@", b.origin.x, b.origin.y, b.size.width, b.size.height, c.string))
    }
}
