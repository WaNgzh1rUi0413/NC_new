#include <iostream>
#include <vector>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <omp.h>
#include <sstream>
#include <stdio.h>
#include <map>
#include <random>
#include <string>
using namespace std;

int main(int argc, char *argv[])
{
  if (argc < 2)
  {
    std::cerr << "Usage: " << argv[0] << " <input_string>" << std::endl;
    return 1;
  }
  string fileName(argv[1]);
  string lineStr;
  string inlineStr;
  stringstream stream;
  double node[10];
  string odDir = "network/";
  if (fileName.find("modified_") != string::npos) {
    odDir = "revised_network/";
  }
  string centerBase = fileName;
  const string originalSuffix = "-original";
  if (centerBase.size() > originalSuffix.size() &&
      centerBase.compare(centerBase.size() - originalSuffix.size(), originalSuffix.size(), originalSuffix) == 0) {
    centerBase = centerBase.substr(0, centerBase.size() - originalSuffix.size());
  }

  string centerPathRevised = "k_center/results/" + centerBase + "_kcenter_k10_binary_search_revised.csv";
  string centerPathPlain = "k_center/results/" + centerBase + "_kcenter_k10_binary_search.csv";

  ifstream nodeFile(centerPathRevised);
  if (!nodeFile.is_open()) {
    nodeFile.open(centerPathPlain);
  }

  if (nodeFile.is_open()) {
    int count = 0;
    getline(nodeFile, lineStr);
    while (getline(nodeFile, lineStr)) { // 当没有读取到文件末尾时循环继续
      stringstream ss(lineStr);
      getline(ss, inlineStr, ',');
      node[count] = stoi(inlineStr) + 1;
      count++;
    }
    nodeFile.close();
    printf("Read node data finish!\n");
  } else {
    cerr << "Read node data wrong: " << centerPathRevised << " or " << centerPathPlain << endl;
    return 1;
  }

  ofstream ofile;
  ofile.open(odDir + fileName + "new_od.csv");
  double ODDemand = 500;
  for (int i = 0; i < 10; i++)
  {
    for (int j = 0; j < 10; j++)
    {
        if(i!=j)
          ofile << node[i] << "," << node[j] << ","  << ODDemand << endl;
    }
  }
  ofile.close();
  cout << "Generate OD finish" << endl;
}
