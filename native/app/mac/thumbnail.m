#import "native.h"
#import <Accelerate/Accelerate.h>
#import <ImageIO/ImageIO.h>

uint64_t sc_thumbnail(const uint8_t *bytes, size_t length, uint32_t side, uint8_t *rgba, size_t room) {
    @autoreleasepool {
        NSURL *file = [NSURL fileURLWithPath:sc_string(bytes, length)];
        CGImageSourceRef source = CGImageSourceCreateWithURL((__bridge CFURLRef)file, NULL);
        if (!source) return 0;
        NSDictionary *how = @{
            (id)kCGImageSourceCreateThumbnailFromImageAlways : @YES,
            (id)kCGImageSourceCreateThumbnailWithTransform : @YES,
            (id)kCGImageSourceThumbnailMaxPixelSize : @(side),
            (id)kCGImageSourceShouldCache : @NO,
        };
        CGImageRef image = CGImageSourceCreateThumbnailAtIndex(source, 0, (__bridge CFDictionaryRef)how);
        CFRelease(source);
        if (!image) return 0;
        size_t width = CGImageGetWidth(image), height = CGImageGetHeight(image);
        CGColorSpaceRef srgb = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
        vImage_CGImageFormat format = { .bitsPerComponent = 8, .bitsPerPixel = 32, .colorSpace = srgb, .bitmapInfo = (CGBitmapInfo)kCGImageAlphaLast };
        vImage_Buffer into = { .data = rgba, .width = width, .height = height, .rowBytes = width * 4 };
        BOOL fits = width * height * 4 <= room;
        BOOL drawn = fits && vImageBuffer_InitWithCGImage(&into, &format, NULL, image, kvImageNoAllocate) == kvImageNoError;
        CGColorSpaceRelease(srgb);
        CGImageRelease(image);
        return drawn ? (uint64_t)width << 32 | height : 0;
    }
}

int32_t sc_draw_svg(const uint8_t *bytes, size_t length, uint32_t side, uint8_t *rgba, size_t room) {
    @autoreleasepool {
        NSImage *image = [[NSImage alloc] initWithData:[NSData dataWithBytes:bytes length:length]];
        if (!image || (size_t)side * side * 4 > room) return 0;
        NSBitmapImageRep *into = [[NSBitmapImageRep alloc] initWithBitmapDataPlanes:NULL pixelsWide:side pixelsHigh:side bitsPerSample:8 samplesPerPixel:4 hasAlpha:YES isPlanar:NO
                                                                      colorSpaceName:NSDeviceRGBColorSpace bytesPerRow:side * 4 bitsPerPixel:32];
        into = [into bitmapImageRepByRetaggingWithColorSpace:NSColorSpace.sRGBColorSpace];
        [NSGraphicsContext saveGraphicsState];
        NSGraphicsContext.currentContext = [NSGraphicsContext graphicsContextWithBitmapImageRep:into];
        [image drawInRect:NSMakeRect(0, 0, side, side)];
        [NSGraphicsContext restoreGraphicsState];
        vImage_Buffer drawn = { .data = into.bitmapData, .width = side, .height = side, .rowBytes = side * 4 };
        vImage_Buffer plain = { .data = rgba, .width = side, .height = side, .rowBytes = side * 4 };
        return vImageUnpremultiplyData_RGBA8888(&drawn, &plain, kvImageNoFlags) == kvImageNoError;
    }
}
