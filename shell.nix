{ pkgs ? import <nixpkgs> { config.allowUnfree = true; } }:

pkgs.mkShell {
  buildInputs = with pkgs; [
    # Use Python 3.11 instead of 3.13 for better package compatibility
    python311
    python311Packages.pip
    python311Packages.virtualenv

    # CUDA support
    cudaPackages.cudatoolkit
    cudaPackages.cudnn
    linuxPackages.nvidia_x11

    # System dependencies that are often needed
    gcc
    pkg-config
    cmake
    libgcc
    stdenv.cc.cc.lib  # Provides libstdc++.so.6 and other C++ runtime libraries
    gnumake
    cmake
    extra-cmake-modules
    # Libraries that compiled Python packages often need
    # opengl
    openssl
    libffi
    zlib
    bzip2
    ncurses
    readline
    sqlite
    tk

    # Additional dependencies for scientific computing
    gfortran
    blas
    lapack

    # Additional C++ libraries for PyTorch compatibility
    gcc-unwrapped
    binutils

    # For packages that need these
    git
    which

    # Spatial libraries (for rtree, etc.)
    # spatialindex  # Comment out if not available

    # Graphics libraries (for matplotlib, pillow, etc.)
    freetype
    libpng
    libjpeg

    # For any Qt-based packages
    qt5.qtbase

    # XML libraries
    libxml2
    libxslt
  ];

  shellHook = ''
    # exec zsh
    # Set up CUDA environment
    export CUDA_PATH=${pkgs.cudaPackages.cudatoolkit}
    export CUDA_HOME=${pkgs.cudaPackages.cudatoolkit}
    export CUDNN_PATH=${pkgs.cudaPackages.cudnn}
    export PATH=$CUDA_PATH/bin:$PATH

    # CRITICAL: Add NVIDIA driver path for NixOS
    export LD_LIBRARY_PATH="/run/opengl-driver/lib:${pkgs.cudaPackages.cudatoolkit}/lib:${pkgs.cudaPackages.cudnn}/lib:${pkgs.stdenv.cc.cc.lib}/lib:${pkgs.zlib}/lib:${pkgs.bzip2}/lib:${pkgs.openssl}/lib:${pkgs.libffi}/lib:${pkgs.gfortran.cc}/lib:$LD_LIBRARY_PATH"

    # Additional environment variables for better compatibility
    export CC=${pkgs.gcc}/bin/gcc
    export CXX=${pkgs.gcc}/bin/g++
    export CFLAGS="-I${pkgs.stdenv.cc.cc}/include"
    export CXXFLAGS="-I${pkgs.stdenv.cc.cc}/include"
    export LDFLAGS="-L${pkgs.stdenv.cc.cc.lib}/lib"
    # Disable pip user installs
    export PIP_USER=false

    # Python version info
    echo "---------------------------------------------------------------------"
    echo "| Using version $(python --version)"
    echo "| Python executable: $(which python)"
    echo "| CUDA Version: $(nvcc --version | grep release || echo 'CUDA not found')"

    # Test CUDA availability
    echo "| Testing CUDA environment..."
    python -c "
import sys
try:
    import torch
    cuda_available = torch.cuda.is_available()
    print(f'| PyTorch CUDA available: {cuda_available}')
    if cuda_available:
        print(f'| GPU device: {torch.cuda.get_device_name(0)}')
except ImportError:
    print('| PyTorch not installed yet')
" 2>/dev/null || echo "| PyTorch not installed yet"

    # Create and activate virtual environment
    if [ ! -d ".venv" ]; then
      echo "| Creating virtual environment with Python 3.11..."
      python -m venv .venv
    fi

    echo "| Activating virtual environment..."
    source .venv/bin/activate
    echo "|- Done."
    echo "---------------------------------------------------------------------"

  '';
}
