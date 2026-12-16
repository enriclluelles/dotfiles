cask "macdown-3000-rc" do
  version "3000.0.9-rc.3"
  sha256 "3ef40b50e1fbcc63fc5f02c4f32d75ab815d4751322d2fce391e65d92264078f"

  url "https://github.com/schuyler/macdown3000/releases/download/v#{version}/MacDown-#{version}.dmg"
  name "MacDown 3000 (release candidate)"
  desc "Markdown editor with live preview and syntax highlighting"
  homepage "https://macdown.app/"

  conflicts_with cask: ["macdown", "macdown-3000"]
  depends_on :macos

  app "MacDown 3000.app"
  binary "#{appdir}/MacDown 3000.app/Contents/SharedSupport/bin/macdown"
end
