{
  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs =
    {
      self,
      nixpkgs,
      flake-utils,
    }:
    flake-utils.lib.eachDefaultSystem (
      system:
      let
        pkgs = nixpkgs.legacyPackages.${system};

        pythonEnv = pkgs.home-assistant.python3Packages.python.withPackages (ps: [
          (ps.toPythonModule pkgs.home-assistant)
          ps.rapidfuzz
          ps.ical
          ps.home-assistant-frontend
          ps.pytest
          ps.pytest-asyncio
        ]);

        fmtTools = with pkgs; [
          treefmt
          nixfmt
          taplo
          ruff
          python3Packages.mdformat
          prettier
        ];
      in
      {
        devShells.default = pkgs.mkShell {
          name = "grocery-categorize-dev";
          packages = [ pythonEnv ] ++ fmtTools;
        };

        checks = {
          tests =
            pkgs.runCommand "grocery-categorize-tests"
              {
                nativeBuildInputs = [ pythonEnv ];
                src = self;
              }
              ''
                cp -r $src/. ./work
                chmod -R u+w ./work
                cd ./work
                export HOME="$TMPDIR"
                ${pkgs.lib.getExe' pythonEnv "pytest"} tests/core tests -v -p no:cacheprovider -o filterwarnings=
                touch $out
              '';

          lint =
            pkgs.runCommand "grocery-categorize-lint"
              {
                nativeBuildInputs = [ pkgs.ruff ];
                src = self;
              }
              ''
                cp -r $src/. ./work
                chmod -R u+w ./work
                cd ./work
                export RUFF_CACHE_DIR="$TMPDIR/ruff-cache"
                ${pkgs.lib.getExe pkgs.ruff} check .
                ${pkgs.lib.getExe pkgs.ruff} format --check .
                touch $out
              '';

          fmt =
            pkgs.runCommand "grocery-categorize-fmt"
              {
                nativeBuildInputs = fmtTools;
                src = self;
              }
              ''
                cp -r $src/. ./work
                chmod -R u+w ./work
                cd ./work
                export HOME="$TMPDIR"
                treefmt --ci --no-cache
                touch $out
              '';
        };

        formatter = pkgs.writeShellApplication {
          name = "treefmt";
          runtimeInputs = fmtTools;
          text = ''exec treefmt "$@"'';
        };
      }
    );
}
