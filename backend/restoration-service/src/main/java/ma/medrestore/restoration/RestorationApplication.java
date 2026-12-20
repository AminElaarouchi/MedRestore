package ma.medrestore.restoration;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication(scanBasePackages = {"ma.medrestore.restoration", "ma.medrestore.demo"})
public class RestorationApplication {
    public static void main(String[] args) {
        SpringApplication.run(RestorationApplication.class, args);
    }
}
