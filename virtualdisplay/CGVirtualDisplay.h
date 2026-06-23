//
//  CGVirtualDisplay.h
//
//  Declarations for Apple's PRIVATE CoreGraphics virtual-display API.
//  These symbols ship inside CoreGraphics.framework but are not in the public
//  SDK headers, so we re-declare the interfaces here and let the linker resolve
//  them at runtime. This is the same technique tools like BetterDisplay use.
//
//  ⚠️  This is an undocumented API. The property/method layout below is known
//      to work on macOS 11–14 (Big Sur → Sonoma). If creation crashes or the
//      display never appears on your macOS version, the most likely culprit is
//      a property type mismatch (e.g. uint32_t vs NSUInteger) — adjust to match
//      your system's runtime and rebuild.
//

#import <Foundation/Foundation.h>
#import <CoreGraphics/CoreGraphics.h>

NS_ASSUME_NONNULL_BEGIN

@interface CGVirtualDisplayMode : NSObject
- (instancetype)initWithWidth:(uint32_t)width
                       height:(uint32_t)height
                  refreshRate:(double)refreshRate;
@property(readonly, nonatomic) uint32_t width;
@property(readonly, nonatomic) uint32_t height;
@property(readonly, nonatomic) double refreshRate;
@end

@interface CGVirtualDisplayDescriptor : NSObject
@property(strong, nonatomic) dispatch_queue_t queue;
@property(copy, nonatomic) NSString *name;
@property(nonatomic) uint32_t maxPixelsWide;
@property(nonatomic) uint32_t maxPixelsHigh;
@property(nonatomic) CGSize sizeInMillimeters;
@property(nonatomic) uint32_t serialNum;
@property(nonatomic) uint32_t productID;
@property(nonatomic) uint32_t vendorID;
@property(copy, nonatomic) void (^terminationHandler)(id _Nullable a, id _Nullable b);
@end

@interface CGVirtualDisplaySettings : NSObject
@property(nonatomic) uint32_t hiDPI;
@property(strong, nonatomic) NSArray<CGVirtualDisplayMode *> *modes;
@end

@interface CGVirtualDisplay : NSObject
- (nullable instancetype)initWithDescriptor:(CGVirtualDisplayDescriptor *)descriptor;
- (BOOL)applySettings:(CGVirtualDisplaySettings *)settings;
@property(readonly, nonatomic) uint32_t displayID;
@end

NS_ASSUME_NONNULL_END
