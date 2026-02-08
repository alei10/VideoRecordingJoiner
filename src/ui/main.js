const { app, BrowserWindow, ipcMain, dialog } = require('electron');
const path = require('path');
const fs = require('fs');
const { spawn } = require('child_process');
const axios = require('axios');

// API基础URL
const API_BASE_URL = 'http://127.0.0.1:8000/api';

let mainWindow;

function createWindow() {
    mainWindow = new BrowserWindow({
        width: 1000,
        height: 700,
        webPreferences: {
            nodeIntegration: true,
            contextIsolation: false,
        },
        title: 'Video Recording Joiner',
    });

    mainWindow.loadFile('index.html');
    mainWindow.on('closed', function () {
        mainWindow = null;
    });
}

app.whenReady().then(createWindow);

app.on('window-all-closed', function () {
    if (process.platform !== 'darwin') app.quit();
});

app.on('activate', function () {
    if (mainWindow === null) createWindow();
});

ipcMain.handle('select-directory', async (event, options) => {
    const result = await dialog.showOpenDialog(mainWindow, {
        properties: ['openDirectory'],
        ...options,
    });
    return result.canceled ? null : result.filePaths[0];
});

ipcMain.handle('scan-directory', async (event, directory) => {
    try {
        const response = await axios.post(`${API_BASE_URL}/scan`, {
            directory
        });
        
        const result = response.data;
        // 转换响应格式以匹配前端期望的格式
        return {
            files: result.files,
            groups: result.day_groups,
            success: true
        };
    } catch (error) {
        console.error('扫描目录错误:', error);
        const errorMessage = error.response?.data?.detail || error.message;
        return { error: errorMessage };
    }
});

ipcMain.handle('merge-videos', async (event, params) => {
    try {
        const response = await axios.post(`${API_BASE_URL}/merge`, {
            input_dir: params.inputDir,
            output_dir: params.outputDir,
            merge_mode: params.mergeMode,
            output_format: params.outputFormat,
            filename_format: params.filenameFormat,
            use_hardware_accel: params.useHardwareAccel
        });
        
        const result = response.data;
        // 转换响应格式以匹配前端期望的格式
        return {
            successCount: result.success_count,
            outputFiles: result.output_files,
            success: true
        };
    } catch (error) {
        console.error('合并视频错误:', error);
        const errorMessage = error.response?.data?.detail || error.message;
        return { error: errorMessage };
    }
});

ipcMain.handle('detect-persons', async (event, params) => {
    try {
        const response = await axios.post(`${API_BASE_URL}/detect-persons`, {
            input_dir: params.inputDir,
            output_dir: params.outputDir,
            conf_threshold: params.confThreshold,
            skip_sec: params.skipSec
        });
        
        const result = response.data;
        // 转换响应格式以匹配前端期望的格式
        return {
            processedCount: result.processed_count,
            extractedCount: result.extracted_count,
            success: true
        };
    } catch (error) {
        console.error('人体检测错误:', error);
        const errorMessage = error.response?.data?.detail || error.message;
        return { error: errorMessage };
    }
});
