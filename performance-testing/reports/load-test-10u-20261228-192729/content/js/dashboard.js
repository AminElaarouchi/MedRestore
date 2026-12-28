/*
   Licensed to the Apache Software Foundation (ASF) under one or more
   contributor license agreements.  See the NOTICE file distributed with
   this work for additional information regarding copyright ownership.
   The ASF licenses this file to You under the Apache License, Version 2.0
   (the "License"); you may not use this file except in compliance with
   the License.  You may obtain a copy of the License at

       http://www.apache.org/licenses/LICENSE-2.0

   Unless required by applicable law or agreed to in writing, software
   distributed under the License is distributed on an "AS IS" BASIS,
   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
   See the License for the specific language governing permissions and
   limitations under the License.
*/
var showControllersOnly = false;
var seriesFilter = "";
var filtersOnlySampleSeries = true;

/*
 * Add header in statistics table to group metrics by category
 * format
 *
 */
function summaryTableHeader(header) {
    var newRow = header.insertRow(-1);
    newRow.className = "tablesorter-no-sort";
    var cell = document.createElement('th');
    cell.setAttribute("data-sorter", false);
    cell.colSpan = 1;
    cell.innerHTML = "Requests";
    newRow.appendChild(cell);

    cell = document.createElement('th');
    cell.setAttribute("data-sorter", false);
    cell.colSpan = 3;
    cell.innerHTML = "Executions";
    newRow.appendChild(cell);

    cell = document.createElement('th');
    cell.setAttribute("data-sorter", false);
    cell.colSpan = 7;
    cell.innerHTML = "Response Times (ms)";
    newRow.appendChild(cell);

    cell = document.createElement('th');
    cell.setAttribute("data-sorter", false);
    cell.colSpan = 1;
    cell.innerHTML = "Throughput";
    newRow.appendChild(cell);

    cell = document.createElement('th');
    cell.setAttribute("data-sorter", false);
    cell.colSpan = 2;
    cell.innerHTML = "Network (KB/sec)";
    newRow.appendChild(cell);
}

/*
 * Populates the table identified by id parameter with the specified data and
 * format
 *
 */
function createTable(table, info, formatter, defaultSorts, seriesIndex, headerCreator) {
    var tableRef = table[0];

    // Create header and populate it with data.titles array
    var header = tableRef.createTHead();

    // Call callback is available
    if(headerCreator) {
        headerCreator(header);
    }

    var newRow = header.insertRow(-1);
    for (var index = 0; index < info.titles.length; index++) {
        var cell = document.createElement('th');
        cell.innerHTML = info.titles[index];
        newRow.appendChild(cell);
    }

    var tBody;

    // Create overall body if defined
    if(info.overall){
        tBody = document.createElement('tbody');
        tBody.className = "tablesorter-no-sort";
        tableRef.appendChild(tBody);
        var newRow = tBody.insertRow(-1);
        var data = info.overall.data;
        for(var index=0;index < data.length; index++){
            var cell = newRow.insertCell(-1);
            cell.innerHTML = formatter ? formatter(index, data[index]): data[index];
        }
    }

    // Create regular body
    tBody = document.createElement('tbody');
    tableRef.appendChild(tBody);

    var regexp;
    if(seriesFilter) {
        regexp = new RegExp(seriesFilter, 'i');
    }
    // Populate body with data.items array
    for(var index=0; index < info.items.length; index++){
        var item = info.items[index];
        if((!regexp || filtersOnlySampleSeries && !info.supportsControllersDiscrimination || regexp.test(item.data[seriesIndex]))
                &&
                (!showControllersOnly || !info.supportsControllersDiscrimination || item.isController)){
            if(item.data.length > 0) {
                var newRow = tBody.insertRow(-1);
                for(var col=0; col < item.data.length; col++){
                    var cell = newRow.insertCell(-1);
                    cell.innerHTML = formatter ? formatter(col, item.data[col]) : item.data[col];
                }
            }
        }
    }

    // Add support of columns sort
    table.tablesorter({sortList : defaultSorts});
}

$(document).ready(function() {

    // Customize table sorter default options
    $.extend( $.tablesorter.defaults, {
        theme: 'blue',
        cssInfoBlock: "tablesorter-no-sort",
        widthFixed: true,
        widgets: ['zebra']
    });

    var data = {"OkPercent": 100.0, "KoPercent": 0.0};
    var dataset = [
        {
            "label" : "FAIL",
            "data" : data.KoPercent,
            "color" : "#FF6347"
        },
        {
            "label" : "PASS",
            "data" : data.OkPercent,
            "color" : "#9ACD32"
        }];
    $.plot($("#flot-requests-summary"), dataset, {
        series : {
            pie : {
                show : true,
                radius : 1,
                label : {
                    show : true,
                    radius : 3 / 4,
                    formatter : function(label, series) {
                        return '<div style="font-size:8pt;text-align:center;padding:2px;color:white;">'
                            + label
                            + '<br/>'
                            + Math.round10(series.percent, -2)
                            + '%</div>';
                    },
                    background : {
                        opacity : 0.5,
                        color : '#000'
                    }
                }
            }
        },
        legend : {
            show : true
        }
    });

    // Creates APDEX table
    createTable($("#apdexTable"), {"supportsControllersDiscrimination": true, "overall": {"data": [1.0, 500, 1500, "Total"], "isController": false}, "titles": ["Apdex", "T (Toleration threshold)", "F (Frustration threshold)", "Label"], "items": [{"data": [1.0, 500, 1500, "API 02 - POST /api/data/import (Noisy PNG)"], "isController": false}, {"data": [1.0, 500, 1500, "API 05 - POST /api/predictions (DnCNN)"], "isController": false}, {"data": [1.0, 500, 1500, "Keycloak 03 - POST Token Exchange"], "isController": false}, {"data": [1.0, 500, 1500, "Keycloak 02 - POST Credentials"], "isController": false}, {"data": [1.0, 500, 1500, "Public 01 - GET / (Frontend)"], "isController": false}, {"data": [1.0, 500, 1500, "API 03 - GET /api/images/{id}"], "isController": false}, {"data": [1.0, 500, 1500, "API 01 - GET /api/models"], "isController": false}, {"data": [1.0, 500, 1500, "API 12 - GET /api/predictions?limit=20"], "isController": false}, {"data": [1.0, 500, 1500, "API 13 - GET /api/observations?limit=20"], "isController": false}, {"data": [1.0, 500, 1500, "API 06 - GET /api/predictions/{id}"], "isController": false}, {"data": [1.0, 500, 1500, "Keycloak 01 - GET OIDC Authorize (PKCE S256)"], "isController": false}, {"data": [1.0, 500, 1500, "API 04 - GET /api/images/{id}/content"], "isController": false}]}, function(index, item){
        switch(index){
            case 0:
                item = item.toFixed(3);
                break;
            case 1:
            case 2:
                item = formatDuration(item);
                break;
        }
        return item;
    }, [[0, 0]], 3);

    // Create statistics table
    createTable($("#statisticsTable"), {"supportsControllersDiscrimination": true, "overall": {"data": ["Total", 981, 0, 0.0, 13.270132517838919, 1, 152, 9.0, 23.0, 34.0, 81.17999999999995, 17.062056490886324, 80.81472515479338, 46.61689780593432], "isController": false}, "titles": ["Label", "#Samples", "FAIL", "Error %", "Average", "Min", "Max", "Median", "90th pct", "95th pct", "99th pct", "Transactions/s", "Received", "Sent"], "items": [{"data": ["API 02 - POST /api/data/import (Noisy PNG)", 108, 0, 0.0, 20.88888888888889, 11, 82, 18.0, 27.400000000000034, 43.0, 81.45999999999998, 1.9979650356118768, 1.8633365322356858, 30.288594949588383], "isController": false}, {"data": ["API 05 - POST /api/predictions (DnCNN)", 103, 0, 0.0, 22.281553398058243, 11, 142, 20.0, 28.0, 37.0, 139.5599999999996, 1.9701229892312693, 1.9239482316711616, 3.009055034333697], "isController": false}, {"data": ["Keycloak 03 - POST Token Exchange", 10, 0, 0.0, 24.5, 9, 41, 22.5, 40.2, 41.0, 41.0, 0.5942123715015746, 2.0559515939746866, 0.3220584630697011], "isController": false}, {"data": ["Keycloak 02 - POST Credentials", 10, 0, 0.0, 68.0, 43, 91, 69.0, 90.2, 91.0, 91.0, 0.5815305885089556, 0.9256785735054663, 1.015293345836241], "isController": false}, {"data": ["Public 01 - GET / (Frontend)", 111, 0, 0.0, 2.360360360360361, 1, 21, 2.0, 3.0, 5.0, 20.399999999999977, 2.014482495780476, 1.4911891912125006, 0.2813193329068438], "isController": false}, {"data": ["API 03 - GET /api/images/{id}", 107, 0, 0.0, 9.738317757009344, 5, 75, 8.0, 12.0, 22.39999999999995, 72.84000000000005, 1.9899202172174593, 1.7392369086031503, 2.6914448250450986], "isController": false}, {"data": ["API 01 - GET /api/models", 111, 0, 0.0, 10.657657657657653, 6, 31, 9.0, 16.0, 21.0, 30.879999999999995, 2.017154902958494, 2.3855220580886094, 2.655395321472705], "isController": false}, {"data": ["API 12 - GET /api/predictions?limit=20", 102, 0, 0.0, 11.754901960784313, 6, 130, 9.0, 13.0, 22.549999999999983, 129.33999999999997, 1.968921918733713, 24.93905556292829, 2.6188199739407394], "isController": false}, {"data": ["API 13 - GET /api/observations?limit=20", 101, 0, 0.0, 12.21782178217822, 6, 95, 9.0, 15.799999999999997, 29.599999999999966, 94.36000000000013, 1.9806640127076267, 22.42933849376385, 2.6363721184770457], "isController": false}, {"data": ["API 06 - GET /api/predictions/{id}", 103, 0, 0.0, 10.737864077669906, 5, 53, 8.0, 15.600000000000009, 38.59999999999998, 52.79999999999997, 1.971706962231283, 1.889770603619901, 2.6764381616225426], "isController": false}, {"data": ["Keycloak 01 - GET OIDC Authorize (PKCE S256)", 10, 0, 0.0, 52.300000000000004, 23, 152, 36.0, 145.60000000000002, 152.0, 152.0, 0.5941417622244668, 4.797694729962569, 0.2222229442695027], "isController": false}, {"data": ["API 04 - GET /api/images/{id}/content", 105, 0, 0.0, 9.457142857142854, 5, 70, 8.0, 13.0, 17.69999999999999, 68.55999999999995, 1.9646733028964898, 27.55339189735985, 2.6726463973972754], "isController": false}]}, function(index, item){
        switch(index){
            // Errors pct
            case 3:
                item = item.toFixed(2) + '%';
                break;
            // Mean
            case 4:
            // Mean
            case 7:
            // Median
            case 8:
            // Percentile 1
            case 9:
            // Percentile 2
            case 10:
            // Percentile 3
            case 11:
            // Throughput
            case 12:
            // Kbytes/s
            case 13:
            // Sent Kbytes/s
                item = item.toFixed(2);
                break;
        }
        return item;
    }, [[0, 0]], 0, summaryTableHeader);

    // Create error table
    createTable($("#errorsTable"), {"supportsControllersDiscrimination": false, "titles": ["Type of error", "Number of errors", "% in errors", "% in all samples"], "items": []}, function(index, item){
        switch(index){
            case 2:
            case 3:
                item = item.toFixed(2) + '%';
                break;
        }
        return item;
    }, [[1, 1]]);

        // Create top5 errors by sampler
    createTable($("#top5ErrorsBySamplerTable"), {"supportsControllersDiscrimination": false, "overall": {"data": ["Total", 981, 0, "", "", "", "", "", "", "", "", "", ""], "isController": false}, "titles": ["Sample", "#Samples", "#Errors", "Error", "#Errors", "Error", "#Errors", "Error", "#Errors", "Error", "#Errors", "Error", "#Errors"], "items": [{"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}]}, function(index, item){
        return item;
    }, [[0, 0]], 0);

});
