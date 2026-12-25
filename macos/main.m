// Embed the project interpreter so macOS attributes microphone access to RVC Mac.
#import <AppKit/AppKit.h>
#import <AVFoundation/AVFoundation.h>
#include <Python.h>

// Called on the audio worker while the main thread services the system prompt.
__attribute__((visibility("default"))) int RVCRequestMicrophone(void) {
    @autoreleasepool {
        AVAuthorizationStatus status = [AVCaptureDevice authorizationStatusForMediaType:AVMediaTypeAudio];
        if (status != AVAuthorizationStatusNotDetermined)
            return status == AVAuthorizationStatusAuthorized;
        dispatch_semaphore_t ready = dispatch_semaphore_create(0);
        __block BOOL granted = NO;
        [AVCaptureDevice requestAccessForMediaType:AVMediaTypeAudio completionHandler:^(BOOL allowed) {
            granted = allowed;
            dispatch_semaphore_signal(ready);
        }];
        dispatch_semaphore_wait(ready, DISPATCH_TIME_FOREVER);
        return granted;
    }
}

int main(int argc, char **argv) {
    @autoreleasepool {
        NSString *root = NSBundle.mainBundle.bundlePath.stringByDeletingLastPathComponent;
        NSString *interpreter = [root stringByAppendingPathComponent:@".venv/bin/python"];
        NSString *entry = [root stringByAppendingPathComponent:@"rvcmac/__main__.py"];
        if (chdir(root.fileSystemRepresentation) || access(interpreter.fileSystemRepresentation, X_OK)
                || access(entry.fileSystemRepresentation, R_OK)) {
            NSAlert *alert = [NSAlert new];
            alert.messageText = @"RVC Mac needs its project folder";
            alert.informativeText = @"Keep the app next to Setup.command and run setup again.";
            [alert runModal];
            return 1;
        }
        PyConfig config;
        PyConfig_InitIsolatedConfig(&config);
        PyStatus status = PyConfig_SetBytesString(&config, &config.executable, interpreter.fileSystemRepresentation);
        if (!PyStatus_Exception(status)) status = PyConfig_SetBytesString(&config, &config.run_command,
            "import sys,os; sys.path.insert(0,os.getcwd()); from rvcmac.__main__ import main; sys.exit(main())");
        if (!PyStatus_Exception(status)) status = PyConfig_SetBytesArgv(&config, argc, argv);
        if (!PyStatus_Exception(status)) status = Py_InitializeFromConfig(&config);
        PyConfig_Clear(&config);
        if (PyStatus_Exception(status)) Py_ExitStatusException(status);
        return Py_RunMain();
    }
}
