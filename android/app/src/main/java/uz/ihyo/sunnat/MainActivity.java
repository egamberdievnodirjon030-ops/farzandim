package uz.ihyo.sunnat;

import android.os.Bundle;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        // Ilovaning o'z plaginini Capacitor ishga tushishidan oldin ro'yxatga olamiz
        registerPlugin(IhyoNativePlugin.class);
        registerPlugin(CarePlugin.class);
        super.onCreate(savedInstanceState);
    }
}
