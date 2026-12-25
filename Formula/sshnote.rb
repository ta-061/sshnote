class Sshnote < Formula
  include Language::Python::Shebang

  desc "Browse your SSH hosts with notes, then connect"
  homepage "https://github.com/ta-061/sshnote"
  url "https://github.com/ta-061/sshnote/archive/refs/tags/v0.1.1.tar.gz"
  sha256 "8909df03d779abf8dd01ca1d2f4ac334332f61ce7fa9b31ca652f855dea26426"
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
