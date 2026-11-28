import os, re, glob
from PIL import Image, ImageDraw

ROOT = os.getcwd()
RES = os.path.join(ROOT, 'android', 'app', 'src', 'main', 'res')
MANIFEST = os.path.join(ROOT, 'android', 'app', 'src', 'main', 'AndroidManifest.xml')
BUILD_GRADLE = os.path.join(ROOT, 'android', 'app', 'build.gradle')
PROGUARD = os.path.join(ROOT, 'android', 'app', 'proguard-rules.pro')
GRADLE_PROPS = os.path.join(ROOT, 'android', 'gradle.properties')
ICON_SRC = os.path.join(ROOT, 'assets', 'icon.png')

# 1. Generate Android Launcher Icons (Legacy, Round, Adaptive 68% Safe-Zone, Dark Splash)
if not os.path.exists(ICON_SRC):
    for alt in ['assets/icon.jpg', 'assets/icon.jpeg', 'assets/icon.webp']:
        if os.path.exists(os.path.join(ROOT, alt)):
            ICON_SRC = os.path.join(ROOT, alt)
            break

src_img = Image.open(ICON_SRC).convert('RGBA')
w, h = src_img.size
if w != h:
    m = min(w, h)
    src_img = src_img.crop(((w - m) // 2, (h - m) // 2, (w + m) // 2, (h + m) // 2))

os.makedirs(os.path.join(ROOT, 'www', 'icons'), exist_ok=True)
src_img.resize((192, 192), Image.LANCZOS).save(os.path.join(ROOT, 'www', 'icons', 'icon-192.png'), 'PNG', optimize=True)
src_img.resize((512, 512), Image.LANCZOS).save(os.path.join(ROOT, 'www', 'icons', 'icon-512.png'), 'PNG', optimize=True)

MIPMAPS = {
    'mipmap-mdpi':    (48,  108),
    'mipmap-hdpi':    (72,  162),
    'mipmap-xhdpi':   (96,  216),
    'mipmap-xxhdpi':  (144, 324),
    'mipmap-xxxhdpi': (192, 432),
}

def make_round(im):
    sz = im.size[0]
    mask = Image.new('L', (sz, sz), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, sz - 1, sz - 1), fill=255)
    out = Image.new('RGBA', (sz, sz), (0, 0, 0, 0))
    out.paste(im, (0, 0), mask)
    return out

def make_adaptive_fg(im, fg_sz):
    inner = int(round(fg_sz * 0.68))
    fg = Image.new('RGBA', (fg_sz, fg_sz), (0, 0, 0, 0))
    scaled = im.resize((inner, inner), Image.LANCZOS)
    off = (fg_sz - inner) // 2
    fg.paste(scaled, (off, off), scaled)
    return fg

for folder, (leg_sz, fg_sz) in MIPMAPS.items():
    out_dir = os.path.join(RES, folder)
    os.makedirs(out_dir, exist_ok=True)
    leg = src_img.resize((leg_sz, leg_sz), Image.LANCZOS)
    leg.save(os.path.join(out_dir, 'ic_launcher.png'), 'PNG', optimize=True)
    make_round(leg).save(os.path.join(out_dir, 'ic_launcher_round.png'), 'PNG', optimize=True)
    make_adaptive_fg(src_img, fg_sz).save(os.path.join(out_dir, 'ic_launcher_foreground.png'), 'PNG', optimize=True)

bg_xml = os.path.join(RES, 'values', 'ic_launcher_background.xml')
os.makedirs(os.path.dirname(bg_xml), exist_ok=True)
with open(bg_xml, 'w', encoding='utf-8') as f:
    f.write('<?xml version="1.0" encoding="utf-8"?>\n<resources>\n    <color name="ic_launcher_background">#0b0d16</color>\n</resources>\n')

for sp in glob.glob(os.path.join(RES, 'drawable*', 'splash.png')):
    with Image.open(sp) as old_sp:
        sw, sh = old_sp.size
    canvas = Image.new('RGBA', (sw, sh), (11, 13, 22, 255))
    logo_sz = int(min(sw, sh) * 0.44)
    logo = src_img.resize((logo_sz, logo_sz), Image.LANCZOS)
    canvas.paste(logo, ((sw - logo_sz) // 2, (sh - logo_sz) // 2), logo)
    canvas.convert('RGB').save(sp, 'PNG', optimize=True)

print('[OK] Generated Android mipmaps, adaptive icons & dark splash from', ICON_SRC)

# 2. Enforce strict HTTPS-only Network Security Config (no cleartext traffic)
net_sec = os.path.join(RES, 'xml', 'network_security_config.xml')
os.makedirs(os.path.dirname(net_sec), exist_ok=True)
with open(net_sec, 'w', encoding='utf-8') as f:
    f.write('<?xml version="1.0" encoding="utf-8"?>\n<network-security-config>\n    <base-config cleartextTrafficPermitted="false" />\n</network-security-config>\n')

# 3. Patch AndroidManifest.xml: Hardware Acceleration + Game Mode + Portrait + Network Security
with open(MANIFEST, 'r', encoding='utf-8') as f:
    mf = f.read()

app_attrs = []
if 'android:hardwareAccelerated=' not in mf:
    app_attrs.append('android:hardwareAccelerated="true"')
if 'android:isGame=' not in mf:
    app_attrs.append('android:isGame="true"')
if 'android:appCategory=' not in mf:
    app_attrs.append('android:appCategory="game"')
if 'android:networkSecurityConfig=' not in mf:
    app_attrs.append('android:networkSecurityConfig="@xml/network_security_config"')
if app_attrs:
    mf = mf.replace('<application', '<application ' + ' '.join(app_attrs), 1)

act_attrs = []
if 'android:screenOrientation=' not in mf:
    act_attrs.append('android:screenOrientation="portrait"')
if 'android:resizeableActivity=' not in mf:
    act_attrs.append('android:resizeableActivity="false"')
if act_attrs:
    mf = mf.replace('<activity', '<activity ' + ' '.join(act_attrs), 1)

with open(MANIFEST, 'w', encoding='utf-8') as f:
    f.write(mf)
print('[OK] Patched AndroidManifest.xml (hardwareAccelerated + Game Mode + Portrait + Security)')

# 4. Patch android/app/build.gradle for R8 Release Shrinking + Signed Release APK
with open(BUILD_GRADLE, 'r', encoding='utf-8') as f:
    bg = f.read()

if 'resourceConfigurations' not in bg:
    bg = bg.replace('defaultConfig {', 'defaultConfig {\n        resourceConfigurations += ["en"]', 1)

if 'signingConfigs {' not in bg:
    signing_block = """    signingConfigs {
        release {
            def ksPath = System.getenv("KEYSTORE_FILE")
            if (ksPath != null && file(ksPath).exists()) {
                storeFile file(ksPath)
                storePassword System.getenv("KEYSTORE_PASSWORD")
                keyAlias System.getenv("KEY_ALIAS")
                keyPassword System.getenv("KEY_PASSWORD")
            }
        }
    }
    buildTypes {"""
    bg = bg.replace('    buildTypes {', signing_block, 1)

bg = re.sub(
    r'release\s*\{[^}]*\}',
    """release {
            minifyEnabled true
            shrinkResources true
            proguardFiles getDefaultProguardFile('proguard-android-optimize.txt'), 'proguard-rules.pro'
            def ksPath = System.getenv("KEYSTORE_FILE")
            signingConfig (ksPath != null && file(ksPath).exists()) ? signingConfigs.release : signingConfigs.debug
        }""",
    bg,
    count=1
)

with open(BUILD_GRADLE, 'w', encoding='utf-8') as f:
    f.write(bg)

with open(PROGUARD, 'a', encoding='utf-8') as f:
    f.write('\n-keep @interface com.getcapacitor.** { *; }\n-keepclassmembers class * { @android.webkit.JavascriptInterface <methods>; }\n')

if os.path.exists(GRADLE_PROPS):
    with open(GRADLE_PROPS, 'r', encoding='utf-8') as f:
        gp = f.read()
    if 'android.r8.optimizedResourceShrinking' not in gp:
        gp += '\nandroid.r8.optimizedResourceShrinking=true\n'
    with open(GRADLE_PROPS, 'w', encoding='utf-8') as f:
        f.write(gp)

print('[OK] Patched build.gradle & proguard-rules.pro (R8 Release Shrinking + Signing)')

# 5. Patch MainActivity.java: LAYER_TYPE_NONE + 60Hz ARR + Edge-to-Edge + Cutouts + AudioFocus
main_java_files = glob.glob(os.path.join(ROOT, 'android', 'app', 'src', 'main', 'java', '**', 'MainActivity.java'), recursive=True)
assert main_java_files, 'MainActivity.java not found!'
main_java = main_java_files[0]

with open(main_java, 'r', encoding='utf-8') as f:
    mj = f.read()
pkg_m = re.search(r'package\s+([^;]+);', mj)
pkg_name = pkg_m.group(1) if pkg_m else 'com.vadz.arcade94'

patched_main = f"""package {pkg_name};

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.graphics.Color;
import android.media.AudioAttributes;
import android.media.AudioFocusRequest;
import android.media.AudioManager;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.WindowManager;
import android.webkit.WebSettings;
import android.webkit.WebView;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {{
    private AudioManager audioManager;
    private AudioFocusRequest focusRequest;
    private boolean noisyRegistered = false;

    private final AudioManager.OnAudioFocusChangeListener focusListener = focusChange -> {{
        if (focusChange == AudioManager.AUDIOFOCUS_LOSS
                || focusChange == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT
                || focusChange == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT_CAN_DUCK) {{
            dispatchJsEvent("arcade94-audio-suspend");
        }} else if (focusChange == AudioManager.AUDIOFOCUS_GAIN) {{
            dispatchJsEvent("arcade94-audio-resume");
        }}
    }};

    private final BroadcastReceiver noisyReceiver = new BroadcastReceiver() {{
        @Override
        public void onReceive(Context context, Intent intent) {{
            if (AudioManager.ACTION_AUDIO_BECOMING_NOISY.equals(intent.getAction())) {{
                dispatchJsEvent("arcade94-audio-suspend");
            }}
        }}
    }};

    @Override
    protected void onCreate(Bundle savedInstanceState) {{
        super.onCreate(savedInstanceState);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        getWindow().getDecorView().setBackgroundColor(Color.parseColor("#0b0d16"));
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {{
            WindowManager.LayoutParams lp = getWindow().getAttributes();
            lp.layoutInDisplayCutoutMode = Build.VERSION.SDK_INT >= Build.VERSION_CODES.R
                    ? WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS
                    : WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
            getWindow().setAttributes(lp);
        }}
        applyImmersiveMode();
        audioManager = (AudioManager) getSystemService(Context.AUDIO_SERVICE);

        if (this.bridge != null && this.bridge.getWebView() != null) {{
            WebView wv = this.bridge.getWebView();
            /* ZERO-LAG FIX: Keep LAYER_TYPE_NONE on hardware-accelerated Activity (no redundant FBO blit!) */
            wv.setLayerType(View.LAYER_TYPE_NONE, null);
            wv.setBackgroundColor(Color.parseColor("#0b0d16"));
            wv.setOverScrollMode(View.OVER_SCROLL_NEVER);
            wv.setHapticFeedbackEnabled(true);
            /* Android 15+ Adaptive Refresh Rate: vote for native 60Hz to eliminate 90Hz pulldown judder */
            if (Build.VERSION.SDK_INT >= 35) {{
                wv.setRequestedFrameRate(60f);
            }}
            WebSettings ws = wv.getSettings();
            ws.setDomStorageEnabled(true);
            ws.setMediaPlaybackRequiresUserGesture(false);
            ws.setSupportZoom(false);
            ws.setBuiltInZoomControls(false);
            ws.setDisplayZoomControls(false);
        }}
    }}

    @Override
    public void onResume() {{
        super.onResume();
        applyImmersiveMode();
        requestGameAudioFocus();
        if (!noisyRegistered) {{
            IntentFilter f = new IntentFilter(AudioManager.ACTION_AUDIO_BECOMING_NOISY);
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {{
                registerReceiver(noisyReceiver, f, Context.RECEIVER_NOT_EXPORTED);
            }} else {{
                registerReceiver(noisyReceiver, f);
            }}
            noisyRegistered = true;
        }}
    }}

    @Override
    public void onPause() {{
        if (noisyRegistered) {{
            try {{ unregisterReceiver(noisyReceiver); }} catch (Exception ignored) {{}}
            noisyRegistered = false;
        }}
        abandonGameAudioFocus();
        super.onPause();
    }}

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {{
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) {{
            applyImmersiveMode();
        }}
    }}

    private void requestGameAudioFocus() {{
        if (audioManager == null) return;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {{
            if (focusRequest == null) {{
                AudioAttributes attrs = new AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_GAME)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                        .build();
                focusRequest = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN)
                        .setAudioAttributes(attrs)
                        .setOnAudioFocusChangeListener(focusListener)
                        .build();
            }}
            audioManager.requestAudioFocus(focusRequest);
        }} else {{
            audioManager.requestAudioFocus(focusListener, AudioManager.STREAM_MUSIC, AudioManager.AUDIOFOCUS_GAIN);
        }}
    }}

    private void abandonGameAudioFocus() {{
        if (audioManager == null) return;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && focusRequest != null) {{
            audioManager.abandonAudioFocusRequest(focusRequest);
        }} else {{
            audioManager.abandonAudioFocus(focusListener);
        }}
    }}

    private void dispatchJsEvent(String name) {{
        if (this.bridge != null && this.bridge.getWebView() != null) {{
            final WebView wv = this.bridge.getWebView();
            wv.post(() -> wv.evaluateJavascript("window.dispatchEvent(new Event('" + name + "'));", null));
        }}
    }}

    private void applyImmersiveMode() {{
        WindowCompat.setDecorFitsSystemWindows(getWindow(), false);
        WindowInsetsControllerCompat ctrl = WindowCompat.getInsetsController(getWindow(), getWindow().getDecorView());
        if (ctrl != null) {{
            ctrl.setSystemBarsBehavior(WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            ctrl.hide(WindowInsetsCompat.Type.systemBars());
        }}
    }}
}}
"""

with open(main_java, 'w', encoding='utf-8') as f:
    f.write(patched_main)
print('[OK] Patched MainActivity.java (LAYER_TYPE_NONE + 60Hz ARR + Cutout + AudioFocus + Immersive)')
