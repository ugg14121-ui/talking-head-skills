import AVFoundation
import CoreVideo
import Foundation
import Vision

@main
struct DetectPerson {
    static func main() async throws {
        let input = URL(fileURLWithPath: CommandLine.arguments[1])
        let expectedFrames = Int64(CommandLine.arguments[2])!
        let movie = AVURLAsset(url: input)
        guard let track = try await movie.loadTracks(withMediaType: .video).first else {
            throw NSError(domain: "DetectPerson", code: 1)
        }
        let reader = try AVAssetReader(asset: movie)
        reader.timeRange = CMTimeRange(start: .zero, duration: CMTime(value: expectedFrames, timescale: 30))
        let frames = AVAssetReaderTrackOutput(track: track, outputSettings: [
            kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA
        ])
        reader.add(frames)
        guard reader.startReading() else {
            throw reader.error ?? NSError(domain: "DetectPerson", code: 2)
        }
        let request = VNGeneratePersonSegmentationRequest()
        request.qualityLevel = .balanced
        request.outputPixelFormat = kCVPixelFormatType_OneComponent8
        let handler = VNSequenceRequestHandler()
        let stdout = FileHandle.standardOutput
        var width = 0
        var height = 0
        var count = 0
        while let sample = frames.copyNextSampleBuffer(), let frame = CMSampleBufferGetImageBuffer(sample) {
            try handler.perform([request], on: frame)
            guard let mask = request.results?.first?.pixelBuffer else {
                throw NSError(domain: "DetectPerson", code: 3)
            }
            CVPixelBufferLockBaseAddress(mask, .readOnly)
            width = CVPixelBufferGetWidth(mask)
            height = CVPixelBufferGetHeight(mask)
            let stride = CVPixelBufferGetBytesPerRow(mask)
            let pixels = CVPixelBufferGetBaseAddress(mask)!
            var packed = Data(capacity: width * height)
            for row in 0..<height {
                packed.append(Data(bytes: pixels.advanced(by: row * stride), count: width))
            }
            CVPixelBufferUnlockBaseAddress(mask, .readOnly)
            try stdout.write(contentsOf: packed)
            count += 1
        }
        guard reader.status == .completed else {
            throw reader.error ?? NSError(domain: "DetectPerson", code: 4)
        }
        FileHandle.standardError.write(Data("\(width) \(height) \(count)\n".utf8))
    }
}
