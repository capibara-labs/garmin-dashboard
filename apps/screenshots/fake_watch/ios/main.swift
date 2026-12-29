// Test only, never shipped: stands in for a watch app and saves a 25-minute walk in the simulator's Apple Health (see build.sh).
import UIKit
import HealthKit
class D: UIResponder, UIApplicationDelegate { var window: UIWindow?; let s = HKHealthStore(); let l = UILabel()
  func application(_ a: UIApplication, didFinishLaunchingWithOptions o: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
    window = UIWindow(frame: UIScreen.main.bounds); let v = UIViewController(); v.view.backgroundColor = .white; l.frame = CGRect(x: 40, y: 200, width: 300, height: 60); l.text = "wait"; v.view.addSubview(l); window!.rootViewController = v; window!.makeKeyAndVisible()
    s.requestAuthorization(toShare: [HKObjectType.workoutType(), HKQuantityType(.distanceWalkingRunning)], read: []) { _, e in
      let end = Date().addingTimeInterval(-3600), c = HKWorkoutConfiguration(); c.activityType = .walking
      let b = HKWorkoutBuilder(healthStore: self.s, configuration: c, device: nil)
      b.beginCollection(withStart: end.addingTimeInterval(-1500)) { _, e1 in
        // the app drops walks without a distance
        let d = HKQuantitySample(type: HKQuantityType(.distanceWalkingRunning), quantity: HKQuantity(unit: .meter(), doubleValue: 1800), start: end.addingTimeInterval(-1500), end: end)
        b.add([d]) { _, _ in b.endCollection(withEnd: end) { _, e2 in b.finishWorkout { w, e3 in
        DispatchQueue.main.async { self.l.text = w != nil ? "saved" : "failed \(String(describing: e)) \(String(describing: e1)) \(String(describing: e3))" } } } } } }
    return true } }
UIApplicationMain(CommandLine.argc, CommandLine.unsafeArgv, nil, NSStringFromClass(D.self))
