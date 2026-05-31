# 备注：先新建一个run.sh文件，包含内容 
# g++ -o temp -std=c++14 -g data.cpp -fopenmp 
# ./temp "63-modified_density"
# 先运行data.cpp，再运行gOD.cpp，最后运行 sh ncrun.sh文件
# 注意网络名称


g++ -o temp -std=c++14 -O2 -DNDEBUG igp.cpp -fopenmp


for i in 1 2 3 4 5 6 7 8 9 10 ; do

    ./temp "63-modified_density" "$i"
    ./temp "63-modified_density" "$i"

    ./temp "18-modified_density" "$i"
    ./temp "26-modified_density" "$i"
    ./temp "33-modified_density" "$i"
    ./temp "38-modified_density" "$i"
    ./temp "51-modified_density" "$i"
    ./temp "52-modified_density" "$i"
    ./temp "60-modified_density" "$i"
    ./temp "65-modified_density" "$i"
    ./temp "103-modified_density" "$i"
    ./temp "115-modified_density" "$i"
    ./temp "126-modified_density" "$i"
    ./temp "131-modified_density" "$i"

    ./temp "18-modified_degree" "$i"
    ./temp "26-modified_degree" "$i"
    ./temp "33-modified_degree" "$i"
    ./temp "38-modified_degree" "$i"
    ./temp "51-modified_degree" "$i"
    ./temp "52-modified_degree" "$i"
    ./temp "60-modified_degree" "$i"
    ./temp "65-modified_degree" "$i"
    ./temp "103-modified_degree" "$i"
    ./temp "115-modified_degree" "$i"
    ./temp "126-modified_degree" "$i"
    ./temp "131-modified_degree" "$i"
done
