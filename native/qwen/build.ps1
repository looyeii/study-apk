param([Parameter(Mandatory)]$Ndk,[Parameter(Mandatory)]$Llama,[Parameter(Mandatory)]$Tools,[Parameter(Mandatory)]$Build,
      [string]$Headers,[string]$Loader,[string[]]$Abis=@('arm64-v8a','x86_64','armeabi-v7a','x86'))
$ErrorActionPreference="Stop"
$cmake=Join-Path $Tools 'cmake/data/bin/cmake.exe'
$ninja=Join-Path $Tools 'bin/ninja.exe'
$stage=Join-Path $Build 'qwen-source'
New-Item -ItemType Directory -Force $stage|Out-Null
foreach($name in 'bridge.cpp','CMakeLists.txt','unsupported.cpp'){
 Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination $stage
}
foreach($abi in $Abis){
 $out=Join-Path $Build "obj-$abi"
 & $cmake -S $stage -B $out -G Ninja "-DCMAKE_MAKE_PROGRAM=$ninja" "-DCMAKE_TOOLCHAIN_FILE=$Ndk/build/cmake/android.toolchain.cmake" "-DLLAMA_DIR=$Llama" "-DANDROID_ABI=$abi" -DANDROID_PLATFORM=android-24 -DANDROID_STL=c++_static -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS_RELEASE="-O3 -DNDEBUG" -DCMAKE_C_FLAGS_RELEASE="-O3 -DNDEBUG"
 if($LASTEXITCODE){throw "configure $abi"}
 & $cmake --build $out --target course_qwen -j 8
 if($LASTEXITCODE){throw "build $abi"}
 $destination=Join-Path $PSScriptRoot $abi
 New-Item -ItemType Directory -Force $destination|Out-Null
 Copy-Item -LiteralPath "$out/libcourse_qwen.so" -Destination $destination
}
if($Headers -and $Loader){
 $common=@('-G','Ninja',"-DCMAKE_MAKE_PROGRAM=$ninja","-DCMAKE_TOOLCHAIN_FILE=$Ndk/build/cmake/android.toolchain.cmake",
           '-DANDROID_ABI=arm64-v8a','-DANDROID_PLATFORM=android-24','-DANDROID_STL=c++_static','-DCMAKE_BUILD_TYPE=Release')
 # Only link against the ICD loader. Android supplies the actual vendor library at runtime.
 & $cmake -S $Loader -B "$Build/icd" @common "-DOPENCL_ICD_LOADER_HEADERS_DIR=$Headers" -DBUILD_TESTING=OFF
 if($LASTEXITCODE){throw 'configure OpenCL'}
 & $cmake --build "$Build/icd" --target OpenCL -j 8
 if($LASTEXITCODE){throw 'build OpenCL'}
 $python=py -3.12 -c "import sys;print(sys.executable)"
 & $cmake -S $stage -B "$Build/gpu" @common "-DLLAMA_DIR=$Llama" "-DPython3_EXECUTABLE=$python" -DGGML_OPENCL=ON "-DOpenCL_INCLUDE_DIR=$Headers" "-DOpenCL_LIBRARY=$Build/icd/libOpenCL.so"
 if($LASTEXITCODE){throw 'configure GPU'}
 & $cmake -E env PYTHONUTF8=1 $cmake --build "$Build/gpu" --target course_qwen -j 8
 if($LASTEXITCODE){throw 'build GPU'}
 Copy-Item "$Build/gpu/libcourse_opencl.so" -Destination "$PSScriptRoot/arm64-v8a"
}
Copy-Item -LiteralPath "$Llama/LICENSE" -Destination (Join-Path $PSScriptRoot '../import/llama-license.txt')
