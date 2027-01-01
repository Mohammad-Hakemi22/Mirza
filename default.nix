{ pkgs ? import <nixpkgs> {} }:
let
  inherit (pkgs) lib;
  tinyasr = pkgs.fetchgit {
    url = "https://github.com/dkaraush/tinyasr.git";
    rev = lib.removeSuffix "\n" (builtins.readFile ./engine/tinyasr.rev);
    nonConeMode = true;
    sparseCheckout = [
      "/Cargo.toml" "/LICENSE" "/LICENSE-EXCEPTION.md" "/src/"
      "/models/fa.tzf.gz" "/models/en-ru-uk.tzf.gz" "/models/silero_vad.onnx.gz"
      "/models/tinylid.bin.gz" "/models/tinypar.tpar.gz"
    ];
    hash = "sha256-sBT7b5H1V2EYHp2db9SSlfYaYW3Snoe5Y+jrplin7JQ=";
  };
  python = pkgs.python3.withPackages (p: [ p.pygobject3 p.pycairo ]);
  runtime = with pkgs; [ pulseaudio libnotify wl-clipboard xclip ffmpeg-headless ];
in pkgs.stdenv.mkDerivation {
  pname = "mirza";
  version = "0.1.0";
  src = lib.fileset.toSource {
    root = ./.;
    fileset = lib.fileset.unions [
      ./Cargo.toml ./Cargo.lock ./engine ./src ./mirza ./LICENSE
      ./scripts ./tests
    ];
  };
  nativeBuildInputs = with pkgs; [ cargo rustc python wrapGAppsHook3 gobject-introspection ];
  buildInputs = with pkgs; [ gtk3 libayatana-appindicator keybinder3 gtk-layer-shell adwaita-icon-theme ];
  dontWrapGApps = true;
  buildPhase = ''
    cp -r ${tinyasr} .tinyasr
    chmod -R u+w .tinyasr
    gzip -d .tinyasr/models/*.gz
    cargo build --release --frozen
    patchShebangs mirza
  '';
  doCheck = true;
  checkPhase = "bash tests/run.sh";
  installPhase = ''
    PREFIX=$out bash scripts/install.sh
  '';
  preFixup = ''
    wrapProgram "$out/lib/mirza/mirza" "''${gappsWrapperArgs[@]}" --suffix PATH : ${lib.makeBinPath runtime}
  '';
  meta.mainProgram = "mirza";
  meta.license = lib.licenses.gpl3Plus;
  meta.platforms = lib.platforms.linux;
}
