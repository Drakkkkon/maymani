#import "MCDiscovery.h"
#include <sys/socket.h>
#include <sys/time.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <ifaddrs.h>
#include <net/if.h>
#include <unistd.h>
#include <string.h>

static const int kDiscoveryPort = 8766;

@implementation MCDiscovery

+ (void)discoverWithTimeout:(NSTimeInterval)timeout completion:(void (^)(NSString *, NSString *))cb {
    dispatch_async(dispatch_get_global_queue(DISPATCH_QUEUE_PRIORITY_DEFAULT, 0), ^{
        NSString *foundHost = nil, *foundName = nil;
        int fd = socket(AF_INET, SOCK_DGRAM, 0);
        if (fd >= 0) {
            int yes = 1;
            setsockopt(fd, SOL_SOCKET, SO_BROADCAST, &yes, sizeof(yes));
            struct timeval tv; tv.tv_sec = 0; tv.tv_usec = 250000;
            setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));

            // Куда слать: общий широковещательный адрес и широковещательные адреса интерфейсов.
            in_addr_t targets[10]; int nt = 0;
            targets[nt++] = htonl(INADDR_BROADCAST);
            struct ifaddrs *list = NULL;
            if (getifaddrs(&list) == 0) {
                for (struct ifaddrs *p = list; p && nt < 10; p = p->ifa_next) {
                    if (!p->ifa_addr || p->ifa_addr->sa_family != AF_INET) continue;
                    if (!(p->ifa_flags & IFF_UP) || !(p->ifa_flags & IFF_BROADCAST) || (p->ifa_flags & IFF_LOOPBACK)) continue;
                    if (!p->ifa_dstaddr) continue;
                    in_addr_t b = ((struct sockaddr_in *)p->ifa_dstaddr)->sin_addr.s_addr;
                    int dup = 0;
                    for (int i = 0; i < nt; i++) if (targets[i] == b) dup = 1;
                    if (!dup && b != 0) targets[nt++] = b;
                }
                freeifaddrs(list);
            }

            const char *msg = "MOE_YT_DISCOVER";
            NSDate *deadline = [NSDate dateWithTimeIntervalSinceNow:timeout];
            while (!foundHost && [deadline timeIntervalSinceNow] > 0) {
                for (int i = 0; i < nt; i++) {
                    struct sockaddr_in to; memset(&to, 0, sizeof(to));
                    to.sin_family = AF_INET; to.sin_port = htons(kDiscoveryPort); to.sin_addr.s_addr = targets[i];
                    sendto(fd, msg, strlen(msg), 0, (struct sockaddr *)&to, sizeof(to));
                }
                for (int k = 0; k < 3 && !foundHost; k++) {
                    char buf[512]; struct sockaddr_in from; socklen_t fl = sizeof(from);
                    ssize_t n = recvfrom(fd, buf, sizeof(buf) - 1, 0, (struct sockaddr *)&from, &fl);
                    if (n <= 0) continue;
                    buf[n] = 0;
                    NSString *reply = [NSString stringWithUTF8String:buf];
                    NSArray *parts = [reply componentsSeparatedByString:@"|"];
                    if ([parts count] >= 2 && [[parts objectAtIndex:0] isEqualToString:@"MOE_YT_HERE"]) {
                        int port = [[parts objectAtIndex:1] intValue];
                        if (port > 0) {
                            foundHost = [NSString stringWithFormat:@"%s:%d", inet_ntoa(from.sin_addr), port];
                            foundName = ([parts count] >= 4) ? [parts objectAtIndex:3] : @"";
                        }
                    }
                }
            }
            close(fd);
        }
        dispatch_async(dispatch_get_main_queue(), ^{ cb(foundHost, foundName); });
    });
}

@end
