#include <iostream>
#include <fstream>
#include <sstream>
#include <string>

using namespace std;

static bool FileExists(const string& path) {
    ifstream f(path.c_str());
    return f.good();
}

static string ResolveInputPath(const string& fileName, const string& suffix) {
    string revised = "../revised_network/" + fileName + suffix;
    if (FileExists(revised)) {
        return revised;
    }
    return "../network/" + fileName + suffix;
}

static string ResolveOutputDir(const string& fileName) {
    if (fileName.find("modified_") != string::npos) {
        return "../revised_network/";
    }
    return "../network/";
}

int main(int argc, char* argv[]) {
    if (argc < 2) {
        cerr << "Usage: " << argv[0] << " <fileName>" << endl;
        return 1;
    }

    string fileName(argv[1]);
    string lineStr;

    // ================== 1. 处理 node 文件：ID 全部 +1 ==================
    {
        string inPath  = ResolveInputPath(fileName, "_node.csv");
        string outPath = ResolveOutputDir(fileName) + fileName + "new_node.csv";

        ifstream nodeIn(inPath.c_str());
        if (!nodeIn.is_open()) {
            cerr << "Cannot open node file: " << inPath << endl;
            return 1;
        }

        ofstream nodeOut(outPath.c_str(), ios::trunc);
        if (!nodeOut.is_open()) {
            cerr << "Cannot open output node file: " << outPath << endl;
            return 1;
        }

        while (getline(nodeIn, lineStr)) {
            if (lineStr.empty()) continue;

            stringstream ss(lineStr);
            string idStr, xStr, yStr;

            if (!getline(ss, idStr, ',')) continue;
            if (!getline(ss, xStr, ','))  continue;
            if (!getline(ss, yStr, ','))  continue;

            // ID → double → int → +1
            double idDouble = 0.0;
            try {
                idDouble = stod(idStr);
            } catch (...) {
                // 这一行ID解析失败，直接跳过
                continue;
            }
            int idInt = static_cast<int>(idDouble);
            idInt += 1;

            nodeOut << idInt << "," << xStr << "," << yStr << "\n";
        }

        nodeIn.close();
        nodeOut.close();
        cout << "Finish writing new_node.csv" << endl;
    }

    // ================== 2. 处理 link 文件：O、D 全部 +1 + 转int-original ==================
    {
        string inPath  = ResolveInputPath(fileName, "_link.csv");
        string outPath = ResolveOutputDir(fileName) + fileName + "new_link.csv";

        ifstream linkIn(inPath.c_str());
        if (!linkIn.is_open()) {
            cerr << "Cannot open link file: " << inPath << endl;
            return 1;
        }

        ofstream linkOut(outPath.c_str(), ios::trunc);
        if (!linkOut.is_open()) {
            cerr << "Cannot open output link file: " << outPath << endl;
            return 1;
        }

        while (getline(linkIn, lineStr)) {
            if (lineStr.empty()) continue;

            stringstream ss(lineStr);
            string oStr, dStr, restStr;

            // 读前两列：起点、终点
            if (!getline(ss, oStr, ',')) continue;
            if (!getline(ss, dStr, ',')) continue;

            // 剩下所有字段整个读出（包括多个逗号）
            if (!getline(ss, restStr)) restStr = "";

            // O,D → double → int → +1
            double oDouble = 0.0, dDouble = 0.0;
            try {
                oDouble = stod(oStr);
                dDouble = stod(dStr);
            } catch (...) {
                // 这一行解析失败，跳过
                continue;
            }
            int oInt = static_cast<int>(oDouble) + 1;
            int dInt = static_cast<int>(dDouble) + 1;

            // 写出：新O，新D，后面原样
            linkOut << oInt << "," << dInt;
            if (!restStr.empty()) {
                linkOut << "," << restStr;
            }
            linkOut << "\n";
            linkOut << dInt << "," << oInt;
            if (!restStr.empty()) {
                linkOut << "," << restStr;
            }
            linkOut << "\n";
        }

        linkIn.close();
        linkOut.close();
        cout << "Finish writing new_link.csv" << endl;
    }

    return 0;
}
