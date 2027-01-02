# The Homebrew formula of tir, written by scripts/packages.py for each release.
#   brew tap abolfazlrwm/tir https://github.com/Abolfazlrwm/tir
#   brew install abolfazlrwm/tir/tir
class Tir < Formula
  desc "Iran's calendar in your terminal: Jalali, Gregorian and Hijri dates, holidays, prayer times"
  homepage "https://abolfazlrwm.github.io/tir/"
  url "https://github.com/Abolfazlrwm/tir/releases/download/v27.01.02.3/tir.pyz"
  version "27.01.02.3"
  sha256 "98be5e4702c2b2fd421575a900f8d7bfd9f31b6efc69c3f678e396da10b328dc"
  license "BSD-3-Clause"

  depends_on "python@3.13"

  def install
    libexec.install "tir.pyz"
    # TIR_COMMAND: tir setup writes this stable command in the startup files of the shells.
    (bin/"tir").write <<~SH
      #!/bin/sh
      export TIR_COMMAND="#{opt_bin}/tir"
      exec "#{Formula["python@3.13"].opt_bin}/python3.13" "#{opt_libexec}/tir.pyz" "$@"
    SH
    chmod 0755, bin/"tir"
  end

  def caveats
    <<~EOS
      To be greeted in every new terminal, run:
        tir setup
    EOS
  end

  test do
    assert_match version.to_s, shell_output("#{bin}/tir --version")
    system bin/"tir", "--offline", "-q", "-H", "-C"
  end
end
