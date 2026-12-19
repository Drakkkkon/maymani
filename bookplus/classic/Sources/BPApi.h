// Связь с программой Book Plus Windows по Wi-Fi (то же API, что у Android).
#import <Foundation/Foundation.h>

typedef void (^BPDone)(NSDictionary *json, NSString *error);

@interface BPApi : NSObject
+ (NSString *)address;      // например 192.168.1.20:8765
+ (NSString *)code;         // 4 цифры
+ (void)setAddress:(NSString *)a code:(NSString *)c;
+ (BOOL)configured;
+ (NSString *)parseCode:(NSString *)raw;   // номер книги из набранного номера или штрихкода
+ (void)get:(NSString *)path done:(BPDone)done;
+ (void)post:(NSString *)path body:(NSDictionary *)body done:(BPDone)done;
@end
