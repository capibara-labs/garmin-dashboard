#!/bin/zsh
# Builds the two stand-in watch apps for the emulator and the iPhone simulator: build.sh <output_dir>  ->  watch.apk and W.app
# They borrow Garmin's package names so the app recognises them, are signed for tests only, and must never leave the simulators.
set -e
here=${0:A:h}; out=${1:A}; mkdir -p $out/classes $out/W.app
export JAVA_HOME=$(ls -d ~/Library/Java/JavaVirtualMachines/jbr-21*/Contents/Home | head -1)
tools=~/Library/Android/sdk/build-tools/35.0.0; jar=~/Library/Android/sdk/platforms/android-35/android.jar
$tools/aapt2 link -o $out/u.apk -I $jar --manifest $here/android/AndroidManifest.xml
$JAVA_HOME/bin/javac -nowarn -source 17 -target 17 -cp $jar -d $out/classes $here/android/Main.java 2>/dev/null
$tools/d8 --lib $jar --min-api 34 --output $out $(find $out/classes -name '*.class')
(cd $out && zip -qj u.apk classes.dex)
$tools/zipalign -f 4 $out/u.apk $out/a.apk
$tools/apksigner sign --ks ~/.android/debug.keystore --ks-pass pass:android --out $out/watch.apk $out/a.apk
cp $here/ios/Info.plist $out/W.app/
xcrun -sdk iphonesimulator swiftc -target arm64-apple-ios17.0-simulator $here/ios/main.swift -o $out/W.app/W \
  -Xlinker -sectcreate -Xlinker __TEXT -Xlinker __entitlements -Xlinker $here/ios/entitlements.plist
codesign -s - -f $out/W.app 2>/dev/null
