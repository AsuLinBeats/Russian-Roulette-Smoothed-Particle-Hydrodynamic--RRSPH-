using UnityEngine;
using System.IO;
using System.Text;
using System.Collections.Generic;

public class DataLogger : MonoBehaviour
{
    public ComputeShader sphShader;
    public int numParticles = 50000;

    ComputeBuffer particleBuffer;
    ComputeBuffer neighbourCountBuffer;

    List<float> fpsData = new List<float>();
    List<int> neighbourCounts = new List<int>();

    float timer = 0f;
    float logInterval = 0.5f; // 每 0.5s 记录一次 FPS

    void Start()
    {
        // 分配粒子数据
        particleBuffer = new ComputeBuffer(numParticles, sizeof(float) * 10);
        neighbourCountBuffer = new ComputeBuffer(numParticles, sizeof(int));

        // 把 buffer 传给 shader
        int kernel = sphShader.FindKernel("ComputeDensityPressure");
        sphShader.SetBuffer(kernel, "neighbourCountBuffer", neighbourCountBuffer);
    }

    void Update()
    {
        timer += Time.deltaTime;

        if (timer >= logInterval)
        {
            timer = 0f;
            float fps = 1.0f / Time.deltaTime;
            fpsData.Add(fps);

            // 读取邻居数数据
            int[] neighbourArray = new int[numParticles];
            neighbourCountBuffer.GetData(neighbourArray);

            int sum = 0;
            for (int i = 0; i < neighbourArray.Length; i++)
                sum += neighbourArray[i];

            int avgNeighbour = sum / numParticles;
            neighbourCounts.Add(avgNeighbour);
        }
    }

    void OnApplicationQuit()
    {
        SaveDataToCSV();
        particleBuffer.Release();
        neighbourCountBuffer.Release();
    }

    void SaveDataToCSV()
    {
        string basePath = Application.dataPath + "/simulation_data";
        string filePath = basePath + ".csv";
        int fileIndex = 0;

        // 🔹 如果文件存在则自动加编号
        while (File.Exists(filePath))
        {
            fileIndex++;
            filePath = basePath + "_" + fileIndex + ".csv";
        }

        StringBuilder sb = new StringBuilder();
        sb.AppendLine("Frame,FPS,AvgNeighbourCount");

        for (int i = 0; i < fpsData.Count; i++)
        {
            sb.AppendLine($"{i},{fpsData[i]},{neighbourCounts[i]}");
        }

        File.WriteAllText(filePath, sb.ToString());
        Debug.Log($"[DataLogger] Data saved to {filePath}");
    }
}
