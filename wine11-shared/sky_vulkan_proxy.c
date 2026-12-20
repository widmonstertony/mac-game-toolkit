// Minimal, zero-CRT Vulkan proxy DLL scoped strictly to Sky.exe in Sky-NativeTouch.
// Forwards all non-intercepted exports directly to Wine's winevulkan.dll.
//
// Applies the exact 3 compatibility adjustments verified in sky_yyb_fix.py:
//   1. Report geometryShader = VK_TRUE in VkPhysicalDeviceFeatures/Features2.
//   2. Map Apple Silicon GPU (0x106B) to desktop NVIDIA GTX 1060 identity.
//   3. Clear geometryShader before forwarding vkCreateDevice to MoltenVK.

#include <stdint.h>
#include <stddef.h>

#define VKAPI_CALL
#define DLL_EXPORT __declspec(dllexport)

typedef void *HMODULE;
typedef void *HANDLE;
typedef int BOOL;
typedef uint32_t DWORD;
typedef const char *LPCSTR;
typedef void *(*FARPROC)(void);

__declspec(dllimport) HMODULE __stdcall LoadLibraryA(LPCSTR lpLibFileName);
__declspec(dllimport) FARPROC __stdcall GetProcAddress(HMODULE hModule, LPCSTR lpProcName);

static HMODULE g_winevulkan = NULL;

static int my_strcmp(const char *a, const char *b) {
    if (!a || !b) return -1;
    while (*a && (*a == *b)) {
        a++;
        b++;
    }
    return (unsigned char)*a - (unsigned char)*b;
}

static void my_memset(void *dst, int val, size_t n) {
    unsigned char *p = (unsigned char *)dst;
    while (n--) *p++ = (unsigned char)val;
}

static void my_memcpy(void *dst, const void *src, size_t n) {
    unsigned char *d = (unsigned char *)dst;
    const unsigned char *s = (const unsigned char *)src;
    while (n--) *d++ = *s++;
}

static HMODULE get_winevulkan(void) {
    if (!g_winevulkan) {
        g_winevulkan = LoadLibraryA("winevulkan.dll");
    }
    return g_winevulkan;
}

static void *resolve_wv(const char *name) {
    HMODULE m = get_winevulkan();
    if (!m) return NULL;
    return (void *)GetProcAddress(m, name);
}

typedef void (*PFN_vkGetPhysicalDeviceFeatures)(void *phy, void *features);
typedef void (*PFN_vkGetPhysicalDeviceProperties)(void *phy, void *props);
typedef int32_t (*PFN_vkCreateDevice)(void *phy, const void *createInfo, const void *alloc, void *device);
typedef void *(*PFN_vkGetInstanceProcAddr)(void *instance, const char *pName);

static void patch_features(void *features) {
    if (!features) return;
    // VkPhysicalDeviceFeatures.geometryShader is at byte offset 0x10 (index 4).
    ((uint32_t *)features)[4] = 1U;
}

static void patch_properties(void *props) {
    if (!props) return;
    // VkPhysicalDeviceProperties:
    //   0x00 apiVersion, 0x04 driverVersion, 0x08 vendorID, 0x0C deviceID,
    //   0x10 deviceType, 0x14 deviceName[256]
    uint32_t *words = (uint32_t *)props;
    if (words[2] == 0x106BU) {
        words[2] = 0x10DEU;  // NVIDIA
        words[3] = 0x1C03U;  // GTX 1060 6GB
        words[4] = 2U;       // VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU
        char *name = (char *)props + 0x14;
        static const char gpu_name[] = "NVIDIA GeForce GTX 1060 6GB";
        my_memset(name, 0, 256);
        my_memcpy(name, gpu_name, sizeof(gpu_name));
    }
}

DLL_EXPORT void VKAPI_CALL vkGetPhysicalDeviceFeatures(void *phy, void *features) {
    PFN_vkGetPhysicalDeviceFeatures fn =
        (PFN_vkGetPhysicalDeviceFeatures)resolve_wv("vkGetPhysicalDeviceFeatures");
    if (fn) {
        fn(phy, features);
        patch_features(features);
    }
}

DLL_EXPORT void VKAPI_CALL vkGetPhysicalDeviceFeatures2(void *phy, void *features2) {
    PFN_vkGetPhysicalDeviceFeatures fn =
        (PFN_vkGetPhysicalDeviceFeatures)resolve_wv("vkGetPhysicalDeviceFeatures2");
    if (fn) {
        fn(phy, features2);
        if (features2) patch_features((char *)features2 + 0x10);
    }
}

DLL_EXPORT void VKAPI_CALL vkGetPhysicalDeviceFeatures2KHR(void *phy, void *features2) {
    PFN_vkGetPhysicalDeviceFeatures fn =
        (PFN_vkGetPhysicalDeviceFeatures)resolve_wv("vkGetPhysicalDeviceFeatures2KHR");
    if (!fn) fn = (PFN_vkGetPhysicalDeviceFeatures)resolve_wv("vkGetPhysicalDeviceFeatures2");
    if (fn) {
        fn(phy, features2);
        if (features2) patch_features((char *)features2 + 0x10);
    }
}

DLL_EXPORT void VKAPI_CALL vkGetPhysicalDeviceProperties(void *phy, void *props) {
    PFN_vkGetPhysicalDeviceProperties fn =
        (PFN_vkGetPhysicalDeviceProperties)resolve_wv("vkGetPhysicalDeviceProperties");
    if (fn) {
        fn(phy, props);
        patch_properties(props);
    }
}

DLL_EXPORT void VKAPI_CALL vkGetPhysicalDeviceProperties2(void *phy, void *props2) {
    PFN_vkGetPhysicalDeviceProperties fn =
        (PFN_vkGetPhysicalDeviceProperties)resolve_wv("vkGetPhysicalDeviceProperties2");
    if (fn) {
        fn(phy, props2);
        if (props2) patch_properties((char *)props2 + 0x10);
    }
}

DLL_EXPORT void VKAPI_CALL vkGetPhysicalDeviceProperties2KHR(void *phy, void *props2) {
    PFN_vkGetPhysicalDeviceProperties fn =
        (PFN_vkGetPhysicalDeviceProperties)resolve_wv("vkGetPhysicalDeviceProperties2KHR");
    if (!fn) fn = (PFN_vkGetPhysicalDeviceProperties)resolve_wv("vkGetPhysicalDeviceProperties2");
    if (fn) {
        fn(phy, props2);
        if (props2) patch_properties((char *)props2 + 0x10);
    }
}

typedef struct VkBaseInStructure {
    uint32_t sType;
    const struct VkBaseInStructure *pNext;
} VkBaseInStructure;

typedef struct VkDeviceCreateInfoMini {
    uint32_t sType;
    const void *pNext;
    uint32_t flags;
    uint32_t queueCreateInfoCount;
    const void *pQueueCreateInfos;
    uint32_t enabledLayerCount;
    const char *const *ppEnabledLayerNames;
    uint32_t enabledExtensionCount;
    const char *const *ppEnabledExtensionNames;
    const void *pEnabledFeatures;
} VkDeviceCreateInfoMini;

DLL_EXPORT int32_t VKAPI_CALL vkCreateDevice(void *phy, const void *createInfo,
                                             const void *alloc, void *device) {
    PFN_vkCreateDevice fn = (PFN_vkCreateDevice)resolve_wv("vkCreateDevice");
    if (!fn) return -3; // VK_ERROR_INITIALIZATION_FAILED
    if (!createInfo) return fn(phy, createInfo, alloc, device);

    VkDeviceCreateInfoMini local_ci;
    my_memcpy(&local_ci, createInfo, sizeof(local_ci));

    uint32_t local_features[55];
    if (local_ci.pEnabledFeatures) {
        my_memcpy(local_features, local_ci.pEnabledFeatures, sizeof(local_features));
        local_features[4] = 0U; // clear geometryShader
        local_ci.pEnabledFeatures = local_features;
    }

    // Walk pNext for VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2 (1000059000)
    // Temporarily clear geometryShader and restore after call.
    uint32_t *saved_ptr = NULL;
    uint32_t saved_val = 0;
    const VkBaseInStructure *node = (const VkBaseInStructure *)local_ci.pNext;
    int guard = 0;
    while (node && guard++ < 64) {
        if (node->sType == 1000059000U) {
            uint32_t *gs = (uint32_t *)((char *)node + 0x20);
            if (*gs) {
                saved_ptr = gs;
                saved_val = *gs;
                *gs = 0U;
            }
            break;
        }
        node = node->pNext;
    }

    int32_t res = fn(phy, &local_ci, alloc, device);
    if (saved_ptr) *saved_ptr = saved_val;
    return res;
}

/* ------------------------------------------------------------------------
 * Native Retina resolution (Sky.exe only).
 *
 * Sky-NativeTouch uses Wine Retina mode and sets SKY_NATIVE_RES=0.
 * In older 1x bottles the optional scaling path told Sky that its
 * Vulkan surface is SKY_SCALE x the window client size. MoltenVK then sizes
 * the CAMetalLayer drawable at physical Retina pixels, and Core Animation
 * maps it 1:1 onto the 2x backing store instead of upscaling a 1x image.
 * The mismatch between drawable and layer size is intentional, so the
 * resulting VK_SUBOPTIMAL_KHR is cleared only when the swapchain exactly
 * matches SKY_SCALE x the current client rect. Real resizes still report it.
 * Set SKY_NATIVE_RES=0 in the environment to disable.
 * ---------------------------------------------------------------------- */

typedef struct { int32_t left, top, right, bottom; } RECT32;
typedef BOOL (__stdcall *PFN_GetClientRect)(void *hwnd, RECT32 *rect);
typedef DWORD (__stdcall *PFN_GetEnvironmentVariableA)(LPCSTR, char *, DWORD);

#define SKY_SCALE 2U
#define VK_SUBOPTIMAL 1000001003
#define MAX_TRACKED 32

typedef struct { uint64_t handle; void *hwnd; uint32_t w, h; } Tracked;
static Tracked g_surfaces[MAX_TRACKED];
static Tracked g_swapchains[MAX_TRACKED];
static volatile long g_lock = 0;
static unsigned g_surface_next = 0, g_swapchain_next = 0;
static int g_native_res = -1;
static PFN_GetClientRect g_get_client_rect = NULL;

static void lock(void) { while (__atomic_exchange_n(&g_lock, 1, __ATOMIC_ACQUIRE)) {} }
static void unlock(void) { __atomic_store_n(&g_lock, 0, __ATOMIC_RELEASE); }

static int native_res_enabled(void) {
    if (g_native_res < 0) {
        int enabled = 1;
        PFN_GetEnvironmentVariableA gev = (PFN_GetEnvironmentVariableA)GetProcAddress(
            LoadLibraryA("kernel32.dll"), "GetEnvironmentVariableA");
        char buf[8];
        if (gev && gev("SKY_NATIVE_RES", buf, sizeof(buf)) == 1 && buf[0] == '0') enabled = 0;
        g_get_client_rect = (PFN_GetClientRect)GetProcAddress(LoadLibraryA("user32.dll"), "GetClientRect");
        if (!g_get_client_rect) enabled = 0;
        g_native_res = enabled;
    }
    return g_native_res;
}

static void track(Tracked *table, unsigned *next, uint64_t handle, void *hwnd, uint32_t w, uint32_t h) {
    lock();
    unsigned slot = MAX_TRACKED;
    for (unsigned i = 0; i < MAX_TRACKED; i++)
        if (table[i].handle == handle) { slot = i; break; }
    if (slot == MAX_TRACKED) slot = (*next)++ % MAX_TRACKED;
    table[slot].handle = handle;
    table[slot].hwnd = hwnd;
    table[slot].w = w;
    table[slot].h = h;
    unlock();
}

static int lookup(Tracked *table, uint64_t handle, Tracked *out) {
    int found = 0;
    lock();
    for (unsigned i = 0; i < MAX_TRACKED; i++)
        if (handle && table[i].handle == handle) { *out = table[i]; found = 1; break; }
    unlock();
    return found;
}

static int client_size(void *hwnd, uint32_t *w, uint32_t *h) {
    RECT32 r;
    if (!hwnd || !g_get_client_rect || !g_get_client_rect(hwnd, &r)) return 0;
    if (r.right <= r.left || r.bottom <= r.top) return 0;
    *w = (uint32_t)(r.right - r.left);
    *h = (uint32_t)(r.bottom - r.top);
    return 1;
}

static void scale_caps(uint64_t surface, uint32_t *caps) {
    /* VkSurfaceCapabilitiesKHR: [2,3] current, [4,5] min, [6,7] max extent. */
    Tracked s;
    uint32_t w, h;
    if (!caps || !native_res_enabled() || !lookup(g_surfaces, surface, &s)) return;
    if (!client_size(s.hwnd, &w, &h)) return;
    if (w > 16384U / SKY_SCALE || h > 16384U / SKY_SCALE) return;
    w *= SKY_SCALE;
    h *= SKY_SCALE;
    /* Fixed extents can already be Retina-sized on some winemac builds.
       Start from the current client size and never shrink the real extent. */
    if (caps[2] != UINT32_MAX && caps[3] != UINT32_MAX &&
        (caps[2] > w || caps[3] > h || (caps[2] == w && caps[3] == h))) return;
    caps[2] = caps[4] = caps[6] = w;
    caps[3] = caps[5] = caps[7] = h;
}

static int swapchain_is_scaled(uint64_t swapchain) {
    Tracked sc;
    uint32_t w, h;
    if (!lookup(g_swapchains, swapchain, &sc) || !client_size(sc.hwnd, &w, &h)) return 0;
    return sc.w == w * SKY_SCALE && sc.h == h * SKY_SCALE;
}

typedef int32_t (*PFN_vkCreateWin32SurfaceKHR)(void *, const void *, const void *, uint64_t *);
typedef int32_t (*PFN_vkGetSurfaceCaps)(void *, uint64_t, void *);
typedef int32_t (*PFN_vkGetSurfaceCaps2)(void *, const void *, void *);
typedef int32_t (*PFN_vkCreateSwapchainKHR)(void *, const void *, const void *, uint64_t *);
typedef int32_t (*PFN_vkQueuePresentKHR)(void *, const void *);
typedef int32_t (*PFN_vkAcquireNextImageKHR)(void *, uint64_t, uint64_t, uint64_t, uint64_t, uint32_t *);
typedef int32_t (*PFN_vkAcquireNextImage2KHR)(void *, const void *, uint32_t *);
typedef void *(*PFN_vkGetDeviceProcAddr)(void *, const char *);
DLL_EXPORT int32_t VKAPI_CALL vkCreateWin32SurfaceKHR(void *instance, const void *info,
                                                      const void *alloc, uint64_t *surface) {
    PFN_vkCreateWin32SurfaceKHR fn = (PFN_vkCreateWin32SurfaceKHR)resolve_wv("vkCreateWin32SurfaceKHR");
    if (!fn) return -7; /* VK_ERROR_EXTENSION_NOT_PRESENT */
    int32_t res = fn(instance, info, alloc, surface);
    /* VkWin32SurfaceCreateInfoKHR.hwnd is at offset 0x20. */
    if (res == 0 && info && surface) {
        track(g_surfaces, &g_surface_next, *surface, *(void *const *)((const char *)info + 0x20), 0, 0);
    }
    return res;
}

DLL_EXPORT int32_t VKAPI_CALL vkGetPhysicalDeviceSurfaceCapabilitiesKHR(void *phy, uint64_t surface, void *caps) {
    PFN_vkGetSurfaceCaps fn = (PFN_vkGetSurfaceCaps)resolve_wv("vkGetPhysicalDeviceSurfaceCapabilitiesKHR");
    if (!fn) return -3;
    int32_t res = fn(phy, surface, caps);
    if (res == 0) scale_caps(surface, (uint32_t *)caps);
    return res;
}

DLL_EXPORT int32_t VKAPI_CALL vkGetPhysicalDeviceSurfaceCapabilities2KHR(void *phy, const void *info, void *caps2) {
    PFN_vkGetSurfaceCaps2 fn = (PFN_vkGetSurfaceCaps2)resolve_wv("vkGetPhysicalDeviceSurfaceCapabilities2KHR");
    if (!fn) return -3;
    int32_t res = fn(phy, info, caps2);
    /* VkPhysicalDeviceSurfaceInfo2KHR.surface @0x10, VkSurfaceCapabilities2KHR caps @0x10. */
    if (res == 0 && info && caps2)
        scale_caps(*(const uint64_t *)((const char *)info + 0x10), (uint32_t *)((char *)caps2 + 0x10));
    return res;
}

DLL_EXPORT int32_t VKAPI_CALL vkCreateSwapchainKHR(void *device, const void *info,
                                                   const void *alloc, uint64_t *swapchain) {
    PFN_vkCreateSwapchainKHR fn = (PFN_vkCreateSwapchainKHR)resolve_wv("vkCreateSwapchainKHR");
    if (!fn) return -3;
    int32_t res = fn(device, info, alloc, swapchain);
    /* VkSwapchainCreateInfoKHR: surface @0x18, imageExtent @0x2C/0x30. */
    if (res == 0 && info && swapchain && native_res_enabled()) {
        Tracked s;
        const char *ci = (const char *)info;
        if (lookup(g_surfaces, *(const uint64_t *)(ci + 0x18), &s))
            track(g_swapchains, &g_swapchain_next, *swapchain, s.hwnd,
                  *(const uint32_t *)(ci + 0x2C), *(const uint32_t *)(ci + 0x30));
    }
    return res;
}

DLL_EXPORT int32_t VKAPI_CALL vkAcquireNextImageKHR(void *device, uint64_t swapchain, uint64_t timeout,
                                                    uint64_t semaphore, uint64_t fence, uint32_t *index) {
    PFN_vkAcquireNextImageKHR fn = (PFN_vkAcquireNextImageKHR)resolve_wv("vkAcquireNextImageKHR");
    if (!fn) return -3;
    int32_t res = fn(device, swapchain, timeout, semaphore, fence, index);
    if (res == VK_SUBOPTIMAL && swapchain_is_scaled(swapchain)) res = 0;
    return res;
}

DLL_EXPORT int32_t VKAPI_CALL vkAcquireNextImage2KHR(void *device, const void *info, uint32_t *index) {
    PFN_vkAcquireNextImage2KHR fn = (PFN_vkAcquireNextImage2KHR)resolve_wv("vkAcquireNextImage2KHR");
    if (!fn) return -3;
    int32_t res = fn(device, info, index);
    /* VkAcquireNextImageInfoKHR.swapchain @0x10. */
    if (res == VK_SUBOPTIMAL && info && swapchain_is_scaled(*(const uint64_t *)((const char *)info + 0x10)))
        res = 0;
    return res;
}

DLL_EXPORT int32_t VKAPI_CALL vkQueuePresentKHR(void *queue, const void *info) {
    PFN_vkQueuePresentKHR fn = (PFN_vkQueuePresentKHR)resolve_wv("vkQueuePresentKHR");
    if (!fn) return -3;
    int32_t res = fn(queue, info);
    if (res != VK_SUBOPTIMAL || !info) return res;
    /* VkPresentInfoKHR: swapchainCount @0x20, pSwapchains @0x28, pResults @0x38. */
    const char *pi = (const char *)info;
    uint32_t count = *(const uint32_t *)(pi + 0x20);
    const uint64_t *chains = *(const uint64_t *const *)(pi + 0x28);
    int32_t *results = *(int32_t *const *)(pi + 0x38);
    /* Without individual results a mixed present cannot identify the
       suboptimal swapchain. Only normalize it if every chain qualifies. */
    if (!count || !chains) return res;
    int32_t overall = 0;
    for (uint32_t i = 0; i < count; i++) {
        int32_t r = results ? results[i] : VK_SUBOPTIMAL;
        if (r == VK_SUBOPTIMAL && swapchain_is_scaled(chains[i])) r = 0;
        if (results) results[i] = r;
        if (r < 0) overall = r;
        else if (r != 0 && overall == 0) overall = r;
    }
    return overall;
}

static void *intercept(const char *pName) {
    if (my_strcmp(pName, "vkCreateWin32SurfaceKHR") == 0) return (void *)&vkCreateWin32SurfaceKHR;
    if (my_strcmp(pName, "vkGetPhysicalDeviceSurfaceCapabilitiesKHR") == 0)
        return (void *)&vkGetPhysicalDeviceSurfaceCapabilitiesKHR;
    if (my_strcmp(pName, "vkGetPhysicalDeviceSurfaceCapabilities2KHR") == 0)
        return (void *)&vkGetPhysicalDeviceSurfaceCapabilities2KHR;
    if (my_strcmp(pName, "vkCreateSwapchainKHR") == 0) return (void *)&vkCreateSwapchainKHR;
    if (my_strcmp(pName, "vkAcquireNextImageKHR") == 0) return (void *)&vkAcquireNextImageKHR;
    if (my_strcmp(pName, "vkAcquireNextImage2KHR") == 0) return (void *)&vkAcquireNextImage2KHR;
    if (my_strcmp(pName, "vkQueuePresentKHR") == 0) return (void *)&vkQueuePresentKHR;
    return NULL;
}

DLL_EXPORT void *VKAPI_CALL vkGetDeviceProcAddr(void *device, const char *pName) {
    PFN_vkGetDeviceProcAddr fn = (PFN_vkGetDeviceProcAddr)resolve_wv("vkGetDeviceProcAddr");
    if (!fn) return NULL;
    void *real = fn(device, pName);
    if (real && pName) {
        void *mine = intercept(pName);
        if (mine) return mine;
    }
    return real;
}

DLL_EXPORT void *VKAPI_CALL vkGetInstanceProcAddr(void *instance, const char *pName) {
    if (pName) {
        if (my_strcmp(pName, "vkGetDeviceProcAddr") == 0)
            return (void *)&vkGetDeviceProcAddr;
        if (my_strcmp(pName, "vkGetPhysicalDeviceFeatures") == 0)
            return (void *)&vkGetPhysicalDeviceFeatures;
        if (my_strcmp(pName, "vkGetPhysicalDeviceFeatures2") == 0)
            return (void *)&vkGetPhysicalDeviceFeatures2;
        if (my_strcmp(pName, "vkGetPhysicalDeviceFeatures2KHR") == 0)
            return (void *)&vkGetPhysicalDeviceFeatures2KHR;
        if (my_strcmp(pName, "vkGetPhysicalDeviceProperties") == 0)
            return (void *)&vkGetPhysicalDeviceProperties;
        if (my_strcmp(pName, "vkGetPhysicalDeviceProperties2") == 0)
            return (void *)&vkGetPhysicalDeviceProperties2;
        if (my_strcmp(pName, "vkGetPhysicalDeviceProperties2KHR") == 0)
            return (void *)&vkGetPhysicalDeviceProperties2KHR;
        if (my_strcmp(pName, "vkCreateDevice") == 0)
            return (void *)&vkCreateDevice;
    }
    PFN_vkGetInstanceProcAddr fn =
        (PFN_vkGetInstanceProcAddr)resolve_wv("vkGetInstanceProcAddr");
    if (!fn) return NULL;
    void *real = fn(instance, pName);
    if (real && pName) {
        void *mine = intercept(pName);
        if (mine) return mine;
    }
    return real;
}

BOOL __stdcall _DllMainCRTStartup(HANDLE hinst, DWORD reason, void *reserved) {
    (void)hinst;
    (void)reason;
    (void)reserved;
    return 1;
}
