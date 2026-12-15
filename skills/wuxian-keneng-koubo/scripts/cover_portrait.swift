import CoreImage
import Foundation
import Vision

let input = URL(fileURLWithPath: CommandLine.arguments[1])
let maskOutput = URL(fileURLWithPath: CommandLine.arguments[2])
let segmentation = VNGeneratePersonSegmentationRequest()
segmentation.qualityLevel = .accurate
segmentation.outputPixelFormat = kCVPixelFormatType_OneComponent8
let detection = VNDetectFaceRectanglesRequest()
let handler = VNImageRequestHandler(url: input)
try handler.perform([segmentation, detection])

guard let mask = segmentation.results?.first,
      let face = detection.results?.max(by: {
          $0.boundingBox.width * $0.boundingBox.height < $1.boundingBox.width * $1.boundingBox.height
      }) else {
    FileHandle.standardError.write(Data("未检测到清晰的人脸，请给出另一帧。\n".utf8))
    exit(1)
}

let image = CIImage(cvPixelBuffer: mask.pixelBuffer)
let gray = CGColorSpace(name: CGColorSpace.linearGray)!
try CIContext().writePNGRepresentation(of: image, to: maskOutput, format: .L8, colorSpace: gray)

let box = face.boundingBox
let coordinates: [Double] = [box.minX, 1 - box.maxY, box.width, box.height]
let data = try JSONEncoder().encode(coordinates)
print(String(decoding: data, as: UTF8.self))
