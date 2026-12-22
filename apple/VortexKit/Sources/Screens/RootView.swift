import Core
import SwiftUI

public struct RootView: View {
    public init() {}

    public var body: some View {
        Text(AppInfo.name)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}
