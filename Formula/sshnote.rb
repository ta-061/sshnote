class Sshnote < Formula
  include Language::Python::Shebang

  desc "Browse your SSH hosts with notes, then connect"
  homepage "https://github.com/ta-061/sshnote"
  url "https://github.com/ta-061/sshnote/archive/refs/tags/v0.1.4.tar.gz"
  sha256 "3b58b13238c545b7f6dbadbf114c1ecb318b8216ed142316996a4d7e6d6d8b1c"
  license "MIT"

  depends_on "python@3.13"

  def install
    rewrite_shebang detected_python_shebang, "sshnote.py"
    bin.install "sshnote.py" => "sshnote"
  end

  test do
    (testpath/"config").write "Host demo\n  HostName 192.0.2.1\n"
    assert_match "192.0.2.1", shell_output("#{bin}/sshnote --config #{testpath}/config list")
  end
end
