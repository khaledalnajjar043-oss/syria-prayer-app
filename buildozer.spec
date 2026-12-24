[app]
title = Syria Prayer Times
package.name = syriaprayer
package.domain = org.masar.prayer
source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,atlas,ttf,json,mp3,ogg,wav,txt
version = 2.0
requirements = python3,kivy,arabic-reshaper,python-bidi,hijridate,plyer,certifi,urllib3,chardet,idna
orientation = portrait
fullscreen = 0
android.permissions = INTERNET,ACCESS_FINE_LOCATION,ACCESS_COARSE_LOCATION,WAKE_LOCK,VIBRATE
android.api = 33
android.minapi = 24
android.ndk = 27.3.13750724
android.build_tools_version = 33.0.2
android.sdk_path = /usr/local/lib/android/sdk
android.ndk_path = /usr/local/lib/android/sdk/ndk/27.3.13750724
android.accept_sdk_license = True
android.archs = arm64-v8a
p4a.branch = master

[buildozer]
log_level = 2
warn_on_root = 1
