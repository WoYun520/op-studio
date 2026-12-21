// Adapted from the instance-mask extraction in Craft Flow.
// MIT License
//
// Copyright (c) 2026 Fini Yang (Upstream: https://github.com/ZSeven-W/craft-flow)
// Copyright (c) 2026 WoYun520 & Orca Plugin Port Contributors
//
// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"), to deal
// in the Software without restriction, including without limitation the rights
// to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
// copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
//
// The above copyright notice and this permission notice shall be included in all
// copies or substantial portions of the Software.
//
// THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
// IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
// FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
// AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
// LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
// OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
// SOFTWARE.

// Keep the sample buffer in linear coverage space. Applying a display colour profile
// to mask samples changes the apparent thickness of hair and other fine detail.
import CoreVideo
import Foundation
import ImageIO
import Vision

enum SplitError: String, Error {
  case usage, unreadableImage, noSubject, unexpectedMask
}

@available(macOS 14, *)
func extract(_ source: URL, _ target: URL) throws {
  guard let file = CGImageSourceCreateWithURL(source as CFURL, nil),
    let image = CGImageSourceCreateImageAtIndex(file, 0, nil)
  else {
    throw SplitError.unreadableImage
  }
  let handler = VNImageRequestHandler(cgImage: image, options: [:])
  let request = VNGenerateForegroundInstanceMaskRequest()
  try handler.perform([request])
  guard let observation = request.results?.first, !observation.allInstances.isEmpty else {
    throw SplitError.noSubject
  }
  let mask = try observation.generateScaledMaskForImage(
    forInstances: observation.allInstances, from: handler
  )
  let width = image.width
  let height = image.height
  let format = CVPixelBufferGetPixelFormatType(mask)
  guard CVPixelBufferGetWidth(mask) == width, CVPixelBufferGetHeight(mask) == height,
    format == kCVPixelFormatType_OneComponent8 || format == kCVPixelFormatType_OneComponent32Float,
    CVPixelBufferLockBaseAddress(mask, .readOnly) == kCVReturnSuccess
  else {
    throw SplitError.unexpectedMask
  }
  defer { CVPixelBufferUnlockBaseAddress(mask, .readOnly) }
  guard let start = CVPixelBufferGetBaseAddress(mask) else { throw SplitError.unexpectedMask }
  let stride = CVPixelBufferGetBytesPerRow(mask)
  var data = Data(capacity: width * height)
  for y in 0..<height {
    let row = start.advanced(by: y * stride)
    if format == kCVPixelFormatType_OneComponent8 {
      data.append(row.assumingMemoryBound(to: UInt8.self), count: width)
    } else {
      let pixels = row.assumingMemoryBound(to: Float.self)
      for x in 0..<width {
        let value = min(1, max(0, pixels[x]))
        data.append(UInt8((value * 255).rounded()))
      }
    }
  }
  try data.write(to: target, options: .atomic)
  print(observation.allInstances.count)
}

do {
  let args = CommandLine.arguments
  guard args.count == 3 else { throw SplitError.usage }
  if #available(macOS 14, *) {
    try extract(URL(fileURLWithPath: args[1]), URL(fileURLWithPath: args[2]))
  } else {
    fputs("Apple Vision requires macOS 14 or newer.\n", stderr)
    exit(1)
  }
} catch {
  fputs("Vision extraction failed: \(error)\n", stderr)
  exit(1)
}
