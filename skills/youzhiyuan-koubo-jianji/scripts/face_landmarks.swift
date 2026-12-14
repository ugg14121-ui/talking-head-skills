import Foundation
import Vision
import ImageIO

let paths = Array(CommandLine.arguments.dropFirst())
for path in paths {
    let handler = VNImageRequestHandler(url: URL(fileURLWithPath: path), options: [:])
    let request = VNDetectFaceLandmarksRequest()
    try handler.perform([request])
    let faces = request.results ?? []
    guard let face = faces.max(by: { $0.boundingBox.width * $0.boundingBox.height < $1.boundingBox.width * $1.boundingBox.height }) else {
        print("null")
        continue
    }
    let b = face.boundingBox
    func rect(_ region: VNFaceLandmarkRegion2D?) -> [Double]? {
        guard let points = region?.normalizedPoints, !points.isEmpty else { return nil }
        let xs = points.map { Double(b.minX + $0.x * b.width) }
        let ys = points.map { Double(1 - (b.minY + $0.y * b.height)) }
        return [xs.min()!, ys.min()!, xs.max()!, ys.max()!]
    }
    let l = face.landmarks
    let box = [Double(b.minX), Double(1 - b.maxY), Double(b.width), Double(b.height)]
    let features = [rect(l?.leftEye),rect(l?.rightEye),rect(l?.leftEyebrow),rect(l?.rightEyebrow),rect(l?.outerLips)].compactMap { $0 }
    let data = try JSONSerialization.data(withJSONObject: ["box":box, "features":features])
    print(String(data:data,encoding:.utf8)!)
}
