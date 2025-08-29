using UnityEngine;
using System.Collections.Generic;
using System.IO;
using System.Text;

public class FPSLogger : MonoBehaviour
{
    // 记录数据的时间间隔（秒）
    public float recordingInterval = 0.5f;

    // 存储时间和FPS数据的列表
    private List<float> timeStamps = new List<float>();
    private List<float> fpsValues = new List<float>();

    private float timeElapsed = 0f;
    private float nextRecordTime = 0f;

    void Update()
    {
        timeElapsed += Time.unscaledDeltaTime;

        // 每隔 recordingInterval 秒记录一次数据
        if (timeElapsed >= nextRecordTime)
        {
            // 计算瞬时FPS
            float currentFPS = 1.0f / Time.unscaledDeltaTime;

            // 将时间和FPS添加到列表中
            timeStamps.Add(timeElapsed);
            fpsValues.Add(currentFPS);

            // 更新下一次记录的时间
            nextRecordTime += recordingInterval;
        }
    }

    // 当程序退出时，将数据写入文件
    void OnApplicationQuit()
    {
        WriteToFile();
    }

    private void WriteToFile()
    {
        // 如果没有任何数据，则不创建文件
        if (timeStamps.Count == 0)
        {
            return;
        }

        // 使用StringBuilder来高效构建CSV内容
        StringBuilder sb = new StringBuilder();
        // 写入表头
        sb.AppendLine("Time(s),FPS");

        // 写入每一行数据
        for (int i = 0; i < timeStamps.Count; i++)
        {
            sb.AppendLine($"{timeStamps[i].ToString("F2")},{fpsValues[i].ToString("F2")}");
        }

        // 定义基础文件路径和文件名
        string directoryPath = Path.Combine(Application.dataPath, ".."); // 项目根目录
        string baseFileName = "fps_log";
        string fileExtension = ".csv";
        string filePath = "";

        // --- 新增逻辑：检查文件是否存在并生成唯一文件名 ---
        int fileIndex = 0;
        bool fileExists = true;

        // 循环直到找到一个不存在的文件名
        while (fileExists)
        {
            string currentFileName;
            if (fileIndex == 0)
            {
                // 第一次尝试使用原始文件名，例如 "fps_log.csv"
                currentFileName = baseFileName + fileExtension;
            }
            else
            {
                // 后续尝试使用带编号的文件名，例如 "fps_log_1.csv", "fps_log_2.csv"
                currentFileName = $"{baseFileName}_{fileIndex}{fileExtension}";
            }

            filePath = Path.Combine(directoryPath, currentFileName);

            // 检查当前文件路径是否存在
            if (File.Exists(filePath))
            {
                fileIndex++; // 如果存在，则增加索引并再次尝试
            }
            else
            {
                fileExists = false; // 如果不存在，则找到唯一文件名，退出循环
            }
        }
        // --- 新增逻辑结束 ---

        // 写入文件
        try
        {
            File.WriteAllText(filePath, sb.ToString());
            Debug.Log($"FPS log saved to: {filePath}");
        }
        catch (System.Exception e)
        {
            Debug.LogError($"Failed to write FPS log: {e.Message}");
        }
    }
}
